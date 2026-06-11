from aiogram.fsm.state import State, StatesGroup


class UserOrder(StatesGroup):
    choose_service    = State()
    enter_description = State()
    upload_payment    = State()


class UserMsg(StatesGroup):
    enter_message = State()


class AdminOrder(StatesGroup):
    set_price     = State()
    enter_message = State()
    upload_file   = State()
    set_note      = State()


class AdminBroadcast(StatesGroup):
    enter_text = State()


class AdminService(StatesGroup):
    set_price = State()


class AdminSearch(StatesGroup):
    enter_query = State()
