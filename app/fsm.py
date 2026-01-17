from aiogram.fsm.state import State, StatesGroup


class UserFlow(StatesGroup):
    choose_platform = State()
    choose_product = State()
    upload_step = State()
