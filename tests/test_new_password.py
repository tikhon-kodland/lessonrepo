import string
from password.new_password import generate_password

def test_password_characters():
    """Тест, что при генерации используются только допустимые символы"""
    valid_characters = string.ascii_letters + string.digits + string.punctuation
    password = generate_password(100)  # Генерируем длинный пароль для более надежной проверки
    for char in password:
        assert char in valid_characters

def test_needed_length():
    """Тест что выдает пароль нужной длины"""
    password = generate_password(15)

    assert len(password) == 15


def test_password_length():
    """Тест, что длина пароля соответствует заданной"""
    for length in (1, 12, 50):
        assert len(generate_password(length)) == length


def test_passwords_differ():
    """Тест, что два сгенерированных подряд пароля различаются"""
    first = generate_password(20)
    second = generate_password(20)
    assert first != second


def test_default_password_length():
    """Тест, что без аргумента генерируется пароль длиной 12 символов"""
    assert len(generate_password()) == 12

def test_password_has_letters():
    password = generate_password(12)
    assert any(char.isalpha() for char in password), "В пароле должна быть хотя бы одна буква"

def test_password_not_empty():
    password = generate_password(15)
    assert len(password) > 0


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