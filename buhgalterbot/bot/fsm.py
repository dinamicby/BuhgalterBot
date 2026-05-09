from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class Upload(StatesGroup):
    checking_duplicate = State()
    choosing_period = State()
    choosing_company = State()
    editing_field = State()


class AdminAddCompany(StatesGroup):
    name = State()
    slug = State()
    unp = State()
    confirm = State()


class AdminEditCompany(StatesGroup):
    name = State()
    unp = State()


class AdminAddTemplate(StatesGroup):
    kind = State()
    document_type = State()
    counterparty = State()
    description = State()
    confirm = State()


class AdminLinkUser(StatesGroup):
    selecting_companies = State()


class AdminAddCounterparty(StatesGroup):
    unp = State()
    name = State()


class AdminReminders(StatesGroup):
    day = State()
    hour = State()


class AdminPurge(StatesGroup):
    confirm1 = State()
    confirm2 = State()
