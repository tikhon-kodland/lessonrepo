import string
from password.new_password import generate_password

def test_password_characters():
    """Тест, что при генерации используются только допустимые символы"""
    valid_characters = string.ascii_letters + string.digits + string.punctuation
    password = generate_password(100)  # Генерируем длинный пароль для более надежной проверки
    for char in password:
        assert char in valid_characters


def test_length():
    """Проверяем длину пароля"""
    password_length = 24
    password = generate_password(password_length)
    assert len(password) == password_length


def test_passwords():
    """Проверяем, что пароли разные"""
    first_password = generate_password(100)
    second_password = generate_password(100)
    assert first_password != second_password