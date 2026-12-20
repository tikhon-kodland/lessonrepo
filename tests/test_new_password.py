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

def test_password_has_letters():
    password = generate_password(12)
    assert any(char.isalpha() for char in password), "В пароле должна быть хотя бы одна буква"

def test_password_not_empty():
    password = generate_password(15)
    assert len(password) > 0

"""
Допиши еще один тест из предложенных. Или придумай свой.
Если сможешь написать больше, то будет круто!

Тест, что длина пароля соответствует заданной
Тест, что два сгенерированных подряд пароля различаются
"""

# Какая-то полезная информация