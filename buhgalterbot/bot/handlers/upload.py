from __future__ import annotations

import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from buhgalterbot.bot.fsm import Upload
from buhgalterbot.bot.keyboards import upload as upload_kb
from buhgalterbot.core.repos.documents import DocumentsRepo
from buhgalterbot.core.repos.user_company import UserCompanyRepo
from buhgalterbot.core.repos.users import UsersRepo
from buhgalterbot.core.services.active_company import ActiveCompanyService
from buhgalterbot.core.services.dedup import sha256_of_file
from buhgalterbot.core.services.period import parse_period

router = Router(name="upload")
log = structlog.get_logger("bot.upload")


@router.message(F.document | F.photo)
async def on_file(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    active_company_svc: ActiveCompanyService,
) -> None:
    if message.from_user is None:
        return
    user = await UsersRepo(session).get_by_tg(message.from_user.id)
    if user is None or user.status != "active":
        await message.answer("У вас нет доступа. Используйте /start.")
        return

    if message.document is not None:
        file_id = message.document.file_id
        unique_id = message.document.file_unique_id
        original = message.document.file_name or "document"
        mime = message.document.mime_type or "application/octet-stream"
        size = message.document.file_size or 0
    elif message.photo:
        ph = message.photo[-1]
        file_id = ph.file_id
        unique_id = ph.file_unique_id
        original = f"photo_{unique_id}.jpg"
        mime = "image/jpeg"
        size = ph.file_size or 0
    else:
        return

    if size > 50 * 1024 * 1024:
        await message.answer("Файл слишком большой (>50 МБ). Telegram bot API ограничен.")
        return

    tmp_dir = Path(tempfile.mkdtemp(prefix="buhg_"))
    tmp_path = tmp_dir / original
    file_obj = await bot.get_file(file_id)
    await bot.download_file(file_obj.file_path, destination=str(tmp_path))  # type: ignore[arg-type]
    sha = sha256_of_file(tmp_path)

    cos = list(await UserCompanyRepo(session).companies_for_user(user.id))
    if not cos:
        await message.answer("Не привязаны к компаниям. Свяжитесь с админом.")
        tmp_path.unlink(missing_ok=True)
        tmp_dir.rmdir()  # noqa: ASYNC240
        return

    if len(cos) == 1:
        company_id = cos[0].id
    else:
        active = await active_company_svc.get(message.from_user.id) or cos[0].id
        company_id = active

    docs = DocumentsRepo(session)
    dup = (
        await docs.find_by_tg_unique(company_id, unique_id)
        or await docs.find_by_sha(company_id, sha)
    )
    if dup is not None:
        await state.set_state(Upload.checking_duplicate)
        await state.update_data(
            tmp_path=str(tmp_path), original=original, mime=mime, size=size,
            tg_file_id=file_id, tg_unique=unique_id, sha=sha,
            company_id=company_id, dup_doc_id=dup.id,
        )
        await message.answer(
            f"⚠ Похоже, этот файл уже загружался (#{dup.id}, "
            f"статус {dup.extraction_status}).",
            reply_markup=upload_kb.duplicate_prompt(),
        )
        return

    await state.set_state(Upload.choosing_period)
    await state.update_data(
        tmp_path=str(tmp_path), original=original, mime=mime, size=size,
        tg_file_id=file_id, tg_unique=unique_id, sha=sha, company_id=company_id,
    )
    today = date.today().replace(day=1)
    await message.answer(
        f"📎 <b>{original}</b> принят.\nК какому месяцу отнести?",
        reply_markup=upload_kb.period_picker(today),
    )


@router.callback_query(F.data == "upl:dup:keep", StateFilter(Upload.checking_duplicate))
async def cb_dup_keep(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.message is None or not isinstance(cq.message, Message):
        return
    data = await state.get_data()
    # Add a "duplicate" suffix to sha so UNIQUE doesn't fail on insert
    data["sha"] = f"{data['sha']}:dup_{datetime.now(UTC).timestamp():.0f}"[:64]
    await state.update_data(**data)
    await state.set_state(Upload.choosing_period)
    today = date.today().replace(day=1)
    await cq.message.edit_text(
        "Хорошо, считаем как другой документ. К какому месяцу отнести?",
        reply_markup=upload_kb.period_picker(today),
    )
    await cq.answer()


@router.callback_query(
    F.data == "upl:dup:replace", StateFilter(Upload.checking_duplicate)
)
async def cb_dup_replace(
    cq: CallbackQuery, state: FSMContext, session: AsyncSession,
) -> None:
    if cq.message is None or not isinstance(cq.message, Message):
        return
    data = await state.get_data()
    dup_id = data.get("dup_doc_id")
    if dup_id:
        repo = DocumentsRepo(session)
        d = await repo.get(int(dup_id))
        if d is not None:
            await repo.soft_delete(d)
    await state.set_state(Upload.choosing_period)
    today = date.today().replace(day=1)
    await cq.message.edit_text(
        "Старый помечен на удаление. К какому месяцу отнести новый?",
        reply_markup=upload_kb.period_picker(today),
    )
    await cq.answer()


@router.callback_query(F.data.startswith("upl:nav:"))
async def cb_nav(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.message is None or not isinstance(cq.message, Message) or cq.data is None:
        return
    focus = parse_period(cq.data.split(":", 2)[2])
    await cq.message.edit_reply_markup(reply_markup=upload_kb.period_navigator(focus))
    await cq.answer()


@router.callback_query(F.data.startswith("upl:period:"))
async def cb_period(
    cq: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    arq: ArqRedis,
) -> None:
    if (
        cq.from_user is None or cq.message is None
        or not isinstance(cq.message, Message) or cq.data is None
    ):
        return
    period = parse_period(cq.data.split(":", 2)[2])
    data = await state.get_data()
    company_id = data["company_id"]

    user = await UsersRepo(session).get_by_tg(cq.from_user.id)
    if user is None:
        await cq.answer("Не зарегистрированы.", show_alert=True)
        return
    cos = list(await UserCompanyRepo(session).companies_for_user(user.id))
    if len(cos) > 1:
        await state.update_data(period_iso=period.isoformat())
        await state.set_state(Upload.choosing_company)
        await cq.message.edit_text(
            "К какой компании?", reply_markup=upload_kb.companies_picker(cos),
        )
        await cq.answer()
        return

    await _enqueue(state, session, arq, period, company_id, user.id, cq.message)
    await cq.answer()


@router.callback_query(F.data.startswith("upl:co:"), StateFilter(Upload.choosing_company))
async def cb_company(
    cq: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    arq: ArqRedis,
) -> None:
    if (
        cq.from_user is None or cq.message is None
        or not isinstance(cq.message, Message) or cq.data is None
    ):
        return
    company_id = int(cq.data.split(":")[-1])
    data = await state.get_data()
    period = parse_period(data["period_iso"])
    user = await UsersRepo(session).get_by_tg(cq.from_user.id)
    if user is None:
        return
    await _enqueue(state, session, arq, period, company_id, user.id, cq.message)
    await cq.answer()


@router.callback_query(F.data == "upl:cancel")
async def cb_cancel(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.message is None or not isinstance(cq.message, Message):
        return
    data = await state.get_data()
    tmp = data.get("tmp_path")
    if tmp:
        Path(str(tmp)).unlink(missing_ok=True)  # noqa: ASYNC240
    await state.clear()
    await cq.message.edit_text("Загрузка отменена.")
    await cq.answer()


async def _enqueue(
    state: FSMContext,
    session: AsyncSession,
    arq: ArqRedis,
    period: date,
    company_id: int,
    user_id: int,
    msg: Message,
) -> None:
    data = await state.get_data()
    docs = DocumentsRepo(session)
    doc = await docs.add(
        company_id=company_id,
        period=period,
        uploaded_by_user_id=user_id,
        uploaded_at=datetime.now(UTC),
        tg_file_id=str(data["tg_file_id"]),
        tg_file_unique_id=str(data["tg_unique"]),
        content_sha256=str(data["sha"]),
        yadisk_path="",
        original_filename=str(data["original"]),
        mime_type=str(data["mime"]),
        size_bytes=int(data["size"]),
        extraction_status="pending",
    )
    await session.commit()
    await arq.enqueue_job(
        "process_document",
        doc_id=doc.id,
        tmp_path=str(data["tmp_path"]),
    )
    await state.clear()
    await msg.edit_text(f"✓ Принято. Обрабатываю #{doc.id}…")
