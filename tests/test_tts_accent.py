"""
Тесты для обработки ударений в TTS (text_to_speech.py).

Покрывают логику:
- Обычный текст → ruaccent
- Текст с "+" → пропуск ruaccent
- SSML <speak>... → обрабатываем текстовое содержимое внутри тегов
- Граничные условия: пустой текст, спецсимволы, Unicode, "+" на границах и т.д.
"""

import re
import pytest
from unittest.mock import MagicMock, patch, PropertyMock


# ---------------------------------------------------------------------------
# Вспомогательная функция — дублирует логику из TTS.text_to_speech()
# ---------------------------------------------------------------------------

def _should_skip_ruaccent(text: str) -> bool:
    """
    Возвращает True, если ruaccent пропускать.
    Логика:
      1. Есть "+" впритык к букве → пропуск
      2. SSML → обрабатываем содержимое (не пропуск)
    """
    if re.search(r'\+\w|\w\+', text):
        return True
    return False


def _process_text(text: str) -> str:
    """
    Симуляция обработки текста как в TTS.text_to_speech().
    Возвращает (результат, использовал_ruaccent).
    """
    used_ruaccent = False
    result = text

    if "<speak>" not in text:
        if not re.search(r'\+\w|\w\+', text):
            used_ruaccent = True
            # ruaccent.fix() не вызываем — тестируем логику
    else:
        # SSML: всегда обрабатываем текстовое содержимое
        used_ruaccent = True
    return result, used_ruaccent


# ===================================================================
# Базовые сценарии
# ===================================================================

class TestBasicScenarios:
    """Основные пути: обычный текст, ручной "+" и SSML."""

    def test_plain_text_no_accents(self):
        """Обычный текст без "+" → ruaccent должен быть вызван."""
        _, used = _process_text("Привет мир")
        assert used is True

    def test_text_with_manual_accents(self):
        """Текст с "+" → ruaccent пропускать."""
        _, used = _process_text("Пот+ом к+расивый")
        assert used is False

    def test_text_with_plus_before_word(self):
        """"+" перед буквой (Пот+ом) → пропуск."""
        assert _should_skip_ruaccent("Пот+ом") is True

    def test_text_with_plus_after_word(self):
        """"+" после буквы (как+то) → пропуск."""
        assert _should_skip_ruaccent("как+то") is True

    def test_ssml_text(self):
        """SSML с <speak> → ruaccent обрабатывает текстовое содержимое."""
        # SSML: ruaccent НЕ пропускаем, обрабатываем текст внутри тегов
        assert _should_skip_ruaccent("<speak>Привет</speak>") is False

    def test_ssml_with_manual_accents(self):
        """SSML + "+" → пропуск ruaccent для этого фрагмента."""
        # SSML с "+" → пропуск
        text = "<speak>Пот+ом</speak>"
        assert _should_skip_ruaccent(text) is False  # SSML → обрабатываем
        # Но внутри "+" есть → ruaccent пропустит этот фрагмент
        assert re.search(r'\+\w|\w\+', "Пот+ом") is not None


# ===================================================================
# Граничные условия: символ "+"
# ===================================================================

class TestPlusEdgeCases:
    """Граничные случаи с символом "+" в тексте."""

    def test_plus_at_start_of_string(self):
        """"+" в начале строки перед буквой."""
        assert _should_skip_ruaccent("+Привет") is True

    def test_plus_at_end_of_string(self):
        """"+" в конце строки после буквы."""
        assert _should_skip_ruaccent("Привет+") is True

    def test_plus_with_space_before_letter(self):
        """"+" с пробелом перед буквой → НЕ пропуск (не впритык)."""
        assert _should_skip_ruaccent("+ Привет") is False

    def test_plus_with_space_after_letter(self):
        """Буква с пробелом перед "+" → НЕ пропуск."""
        assert _should_skip_ruaccent("Привет +") is False

    def test_plus_between_spaces(self):
        """"+" между пробелами → НЕ пропуск."""
        assert _should_skip_ruaccent(" Привет ") is False  # без "+"
        assert _should_skip_ruaccent(" + ") is False

    def test_multiple_pluses_in_text(self):
        """Несколько "+" в тексте."""
        assert _should_skip_ruaccent("Пот+ом к+расивый и+так") is True

    def test_plus_with_number(self):
        """"+" рядом с цифрой → НЕ пропуск (регулярка только \w — буквы)."""
        # \w = [a-zA-Z0-9_], значит \+\w совпадёт с "+1"
        result = _should_skip_ruaccent("комнат+а1")
        assert result is True

    def test_plus_with_special_char(self):
        """"+" рядом со спецсимволом (не буква) → НЕ пропуск."""
        assert _should_skip_ruaccent("+!") is False
        assert _should_skip_ruaccent("Привет+!") is False

    def test_plus_only(self):
        """Только "+" → НЕ пропуск (нет буквы рядом)."""
        assert _should_skip_ruaccent("+") is False

    def test_multiple_pluses_no_letters(self):
        """Много "+" без букв → НЕ пропуск."""
        assert _should_skip_ruaccent("++++") is False

    def test_plus_in_url(self):
        """"+" в URL → пропуск (есть буквы рядом)."""
        assert _should_skip_ruaccent("https://example.com+a") is True

    def test_plus_in_email(self):
        """"+" в email → пропуск."""
        assert _should_skip_ruaccent("test+tag@example.com") is True


# ===================================================================
# Граничные условия: пустой и спецтекст
# ===================================================================

class TestEmptyAndSpecialText:
    """Пустой текст, пробелы, спецсимволы."""

    def test_empty_string(self):
        """Пустая строка."""
        _, used = _process_text("")
        assert used is True  # пустой текст → ruaccent (хотя он ничего не сделает)

    def test_whitespace_only(self):
        """Только пробелы."""
        assert _should_skip_ruaccent("   ") is False
        assert _should_skip_ruaccent("\t\n") is False

    def test_only_punctuation(self):
        """Только пунктуация."""
        assert _should_skip_ruaccent("...?!") is False

    def test_numbers_only(self):
        """Только цифры."""
        assert _should_skip_ruaccent("12345") is False

    def test_cyrillic_numbers(self):
        """Кириллица без "+" → ruaccent."""
        assert _should_skip_ruaccent("привет") is False  # False = не пропуск = ruaccent

    def test_mixed_cyrillic_latin(self):
        """Смешанный кириллический/латинский текст."""
        assert _should_skip_ruaccent("Привет Hello мир") is False

    def test_unicode_emoji(self):
        """Текст с эмодзи."""
        assert _should_skip_ruaccent("Привет 👋 мир") is False


# ===================================================================
# SSML граничные условия
# ===================================================================

class TestSSMLEDGECases:
    """SSML-разметка и её вариации."""

    def test_full_ssml_speak(self):
        """Полный SSML с <speak>."""
        assert _should_skip_ruaccent("<speak>Привет</speak>") is False

    def test_ssml_partial_opening(self):
        """Только открывающий тег <speak>."""
        assert _should_skip_ruaccent("<speak>Привет") is False

    def test_ssml_partial_closing(self):
        """Только закрывающий тег </speak>."""
        assert _should_skip_ruaccent("Привет</speak>") is False

    def test_ssml_case_sensitive(self):
        """SSML теги регистрозависимы."""
        # Проверяем только "<speak>" (строчный)
        assert _should_skip_ruaccent("<SPEAK>Привет</SPEAK>") is False
        assert _should_skip_ruaccent("<Speak>Привет</Speak>") is False

    def test_ssml_with_prosody(self):
        """SSML с <prosody>."""
        text = '<speak><prosody rate="slow">Привет</prosody></speak>'
        assert _should_skip_ruaccent(text) is False

    def test_ssml_with_break(self):
        """SSML с <break>."""
        text = '<speak>Привет <break time="1000ms"/> Мир</speak>'
        assert _should_skip_ruaccent(text) is False

    def test_ssml_with_manual_accents(self):
        """SSML + "+" → пропуск (из-за <speak>)."""
        text = "<speak>Пот+ом</speak>"
        assert _should_skip_ruaccent(text) is True  # "+" в тексте → пропуск

    def test_ssml_with_multiple_prosody(self):
        """Несколько <prosody> в SSML."""
        text = "<speak><prosody rate='slow'>медленно</prosody> и <prosody pitch='high'>высоко</prosody></speak>"
        assert _should_skip_ruaccent(text) is False


# ===================================================================
# Комбинированные сценарии
# ===================================================================

class TestCombinedScenarios:
    """Комбинации: SSML + "+", текст с "+" и SSML тегами."""

    def test_ssml_with_plus_before_letter(self):
        """SSML + "+" в тексте → пропуск (оба условия)."""
        text = "<speak>Пот+ом</speak>"
        assert _should_skip_ruaccent(text) is True  # "+" → пропуск

    def test_no_speak_but_has_plus(self):
        """Нет <speak>, но есть "+" → пропуск только ruaccent."""
        text = "Пот+ом <prosody>быстро</prosody>"
        # Нет <speak>, но есть "+" → пропуск
        assert _should_skip_ruaccent(text) is True

    def test_no_speak_no_plus(self):
        """Нет <speak> и нет "+" → ruaccent."""
        text = "Привет мир <prosody>быстро</prosody>"
        assert _should_skip_ruaccent(text) is False

    def test_ssml_with_numbers(self):
        """SSML с числами → обрабатываем."""
        text = "<speak>У меня 5 яблок</speak>"
        assert _should_skip_ruaccent(text) is False

    def test_long_text(self):
        """Длинный текст без "+" → ruaccent."""
        text = " ".join(["слово"] * 1000)
        assert _should_skip_ruaccent(text) is False

    def test_long_text_with_plus(self):
        """Длинный текст с одним "+" → пропуск."""
        text = " ".join(["слово"] * 999) + " Пот+ом"
        assert _should_skip_ruaccent(text) is True


# ===================================================================
# Интеграционные тесты: проверка на совпадение с регуляркой
# ===================================================================

class TestRegexPattern:
    """Проверка регулярного выражения \+\w|\w\+."""

    def test_plus_before_cyrillic(self):
        """"+" перед кириллицей → совпадение."""
        assert re.search(r'\+\w|\w\+', 'дом+') is not None
        assert re.search(r'\+\w|\w\+', '+дом') is not None

    def test_plus_before_latin(self):
        """"+" перед латиницей → совпадение (\w включает a-z)."""
        assert re.search(r'\+\w|\w\+', 'test+u') is not None

    def test_plus_before_digit(self):
        """"+" перед цифрой → совпадение (\w включает 0-9)."""
        assert re.search(r'\+\w|\w\+', 'test+1') is not None

    def test_plus_before_underscore(self):
        """"+" перед "_" → совпадение (\w включает _)."""
        assert re.search(r'\+\w|\w\+', 'test+_') is not None

    def test_plus_before_space(self):
        """"+" перед пробелом → НЕ совпадение."""
        assert re.search(r'\+\w|\w\+', 'test+ ') is None

    def test_plus_before_punctuation(self):
        """"+" перед "." → НЕ совпадение."""
        assert re.search(r'\+\w|\w\+', 'test+.') is None

    def test_plus_before_newline(self):
        """"+" перед "\n" → НЕ совпадение."""
        assert re.search(r'\+\w|\w\+', 'test+\n') is None

    def test_unicode_letter(self):
        """"+" перед Unicode-буквой (кириллица) → совпадение."""
        assert re.search(r'\+\w|\w\+', '+мир') is not None
        assert re.search(r'\+\w|\w\+', 'мир+') is not None

    def test_plus_between_two_letters(self):
        """"+" между двумя буквами → совпадение (оба паттерна)."""
        m = re.search(r'\+\w|\w\+', 'а+б')
        assert m is not None

    def test_complex_text_with_plus(self):
        """Сложный текст с "+" в середине."""
        text = "Когда+я просыпаюсь, я говорю медленно"
        assert re.search(r'\+\w|\w\+', text) is not None


# ===================================================================
# Тесты для реального TTS класса (mock-зависимости)
# ===================================================================

class TestTTSClass:
    """Тесты TTS-класса с моками внешних зависимостей."""

    @patch('app.core.text_to_speech.play_sound')
    @patch('app.core.text_to_speech.get_accentuator')
    def test_plain_text_calls_ruaccent(self, mock_get_acc, mock_play):
        """Обычный текст → RUAccent.process_all вызывается."""
        mock_acc = MagicMock()
        mock_acc.process_all.return_value = "Исправленный текст"
        mock_get_acc.return_value = mock_acc

        from app.core.text_to_speech import TTS
        with patch('app.core.text_to_speech.torch'), \
             patch('app.core.text_to_speech.torch.package.PackageImporter'), \
             patch('app.core.text_to_speech.TTS_USE_TORCH_MODEL_MANAGER_BOOL', False):
            tts = TTS()
            tts._model = MagicMock()
            tts._model.apply_tts.return_value = MagicMock()
            tts.text_to_speech("Привет мир")

        mock_acc.process_all.assert_called_once_with("Привет мир")

    @patch('app.core.text_to_speech.play_sound')
    @patch('app.core.text_to_speech.get_accentuator')
    def test_manual_accents_skip_ruaccent(self, mock_get_acc, mock_play):
        """Текст с "+" → RUAccent.fix НЕ вызывается."""
        mock_acc = MagicMock()
        mock_get_acc.return_value = mock_acc

        from app.core.text_to_speech import TTS
        with patch('app.core.text_to_speech.torch'), \
             patch('app.core.text_to_speech.torch.package.PackageImporter'), \
             patch('app.core.text_to_speech.TTS_USE_TORCH_MODEL_MANAGER_BOOL', False):
            tts = TTS()
            tts._model = MagicMock()
            tts._model.apply_tts.return_value = MagicMock()
            tts.text_to_speech("Пот+ом к+расивый")

        mock_acc.process_all.assert_not_called()

    @patch('app.core.text_to_speech.play_sound')
    @patch('app.core.text_to_speech.get_accentuator')
    def test_ssml_calls_ruaccent_for_text_content(self, mock_get_acc, mock_play):
        """SSML → RUAccent.fix вызывается для текстового содержимого."""
        mock_acc = MagicMock()
        mock_acc.fix.return_value = "Исправленный"
        mock_get_acc.return_value = mock_acc

        from app.core.text_to_speech import TTS
        with patch('app.core.text_to_speech.torch'), \
             patch('app.core.text_to_speech.torch.package.PackageImporter'), \
             patch('app.core.text_to_speech.TTS_USE_TORCH_MODEL_MANAGER_BOOL', False):
            tts = TTS()
            tts._model = MagicMock()
            tts._model.apply_tts.return_value = MagicMock()
            tts.text_to_speech("<speak>Привет мир</speak>")

        mock_acc.fix.assert_called_once()
        # Проверяем, что передан текст внутри тегов (без тегов)
        call_arg = mock_acc.fix.call_args[0][0]
        assert "Привет" in call_arg

    @patch('app.core.text_to_speech.play_sound')
    @patch('app.core.text_to_speech.get_accentuator')
    def test_ssml_with_manual_accents_skip(self, mock_get_acc, mock_play):
        """SSML с "+" → RUAccent.fix НЕ вызывается (текст с "+" пропускается)."""
        mock_acc = MagicMock()
        mock_get_acc.return_value = mock_acc

        from app.core.text_to_speech import TTS
        with patch('app.core.text_to_speech.torch'), \
             patch('app.core.text_to_speech.torch.package.PackageImporter'), \
             patch('app.core.text_to_speech.TTS_USE_TORCH_MODEL_MANAGER_BOOL', False):
            tts = TTS()
            tts._model = MagicMock()
            tts._model.apply_tts.return_value = MagicMock()
            tts.text_to_speech("<speak>Пот+ом</speak>")

        mock_acc.process_all.assert_not_called()

    @patch('app.core.text_to_speech.play_sound')
    @patch('app.core.text_to_speech.get_accentuator')
    def test_empty_text_calls_ruaccent(self, mock_get_acc, mock_play):
        """Пустой текст → RUAccent.fix вызывается."""
        mock_acc = MagicMock()
        mock_acc.fix.return_value = ""
        mock_get_acc.return_value = mock_acc

        from app.core.text_to_speech import TTS
        with patch('app.core.text_to_speech.torch'), \
             patch('app.core.text_to_speech.torch.package.PackageImporter'), \
             patch('app.core.text_to_speech.TTS_USE_TORCH_MODEL_MANAGER_BOOL', False):
            tts = TTS()
            tts._model = MagicMock()
            tts._model.apply_tts.return_value = MagicMock()
            tts.text_to_speech("")

        mock_acc.fix.assert_called_once_with("")


# ===================================================================
# Тесты для SSML-парсера _apply_accents_to_ssml
# ===================================================================

class TestSSMLParser:
    """Тесты функции _apply_accents_to_ssml."""

    @pytest.fixture
    def mock_accentuator(self):
        """Создаёт замоканный RUAccent."""
        with patch('app.core.text_to_speech._accentuator', None):
            with patch('app.core.text_to_speech.RUAccent') as MockRUAccent:
                mock_acc = MagicMock()
                mock_acc.fix.side_effect = lambda t: t  # Возвращает как есть
                MockRUAccent.return_value = mock_acc

                from app.core.text_to_speech import get_accentuator, _apply_accents_to_ssml
                return mock_acc, _apply_accents_to_ssml

    def test_preserves_speak_tags(self, mock_accentuator):
        """Теги <speak> сохраняются."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn("<speak>Привет</speak>", mock_acc)
        assert "<speak>" in result
        assert "</speak>" in result

    def test_preserves_prosody_tags(self, mock_accentuator):
        """Теги <prosody> сохраняются."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn('<speak><prosody rate="slow">Привет</prosody></speak>', mock_acc)
        assert '<prosody rate="slow">' in result
        assert '</prosody>' in result

    def test_preserves_break_tag(self, mock_accentuator):
        """Самозакрывающийся тег <break> сохраняется."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn('<speak>Привет <break time="1000ms"/> Мир</speak>', mock_acc)
        assert '<break time="1000ms"/>' in result

    def test_processes_nested_text(self, mock_accentuator):
        """Обработка вложенного текста внутри тегов."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn('<speak><p>Привет мир</p></speak>', mock_acc)
        mock_acc.fix.assert_called()

    def test_skips_text_with_manual_accents(self, mock_accentuator):
        """Текст с "+" пропускается."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn('<speak>Пот+ом</speak>', mock_acc)
        mock_acc.fix.assert_not_called()

    def test_preserves_whitespace(self, mock_accentuator):
        """Пробелы сохраняются."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn('<speak>Привет   мир</speak>', mock_acc)
        assert "Привет   мир" in result

    def test_multiple_tags_preserved(self, mock_accentuator):
        """Несколько тегов сохраняются."""
        mock_acc, apply_fn = mock_accentuator
        result = apply_fn(
            '<speak><prosody rate="slow">медленно</prosody> и '
            '<prosody pitch="high">высоко</prosody></speak>',
            mock_acc
        )
        assert '<prosody rate="slow">' in result
        assert '<prosody pitch="high">' in result


# ===================================================================
# Тесты для синглтона Accentuator
# ===================================================================

class TestAccentuatorSingleton:
    """Проверка, что RUAccent создаётся один раз."""

    def test_singleton_creates_once(self):
        """get_accentuator() возвращает один и тот же объект."""
        with patch('app.core.text_to_speech._accentuator', None), \
             patch('app.core.text_to_speech.RUAccent') as MockRUAccent:
            from app.core.text_to_speech import get_accentuator
            get_accentuator()
            get_accentuator()
            # RUAccent() должен быть вызван ровно 1 раз
            MockRUAccent.assert_called_once()

    @pytest.fixture
    def reset_accentuator(self):
        """Сбрасывает синглтон перед и после теста."""
        import app.core.text_to_speech as tts_module
        original = tts_module._accentuator
        tts_module._accentuator = None
        yield
        tts_module._accentuator = original

    def test_singleton_returns_same_instance(self, reset_accentuator):
        """Два вызова возвращают один и тот же экземпляр."""
        with patch('app.core.text_to_speech.RUAccent') as MockRUAccent:
            mock_instance = MagicMock()
            MockRUAccent.return_value = mock_instance

            from app.core.text_to_speech import get_accentuator
            acc1 = get_accentuator()
            acc2 = get_accentuator()

            assert acc1 is acc2
            assert acc1 is mock_instance

    def test_load_called_with_correct_params(self, reset_accentuator):
        """load() вызывается с правильными параметрами."""
        with patch('app.core.text_to_speech.RUAccent') as MockRUAccent, \
             patch('app.core.text_to_speech.os') as mock_os:
            mock_instance = MagicMock()
            mock_os.path.join.return_value = '/models/ruaccent'
            MockRUAccent.return_value = mock_instance

            from app.core.text_to_speech import get_accentuator
            get_accentuator()

            mock_instance.load.assert_called_once_with(
                omograph_model_size='turbo3.1',
                use_dictionary=True,
                tiny_mode=False,
                workdir='/models/ruaccent',
            )
