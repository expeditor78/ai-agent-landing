#!/bin/bash
# ============================================
# Скрипт запуска всех тестов для лендинга
# ============================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo "🧪 Запуск тестов AI Agent Setup Landing"
echo "============================================"
echo ""

# Проверяем зависимости
echo "📦 Проверка зависимостей..."

if ! command -v python3 &> /dev/null; then
    echo "❌ python3 не установлен"
    exit 1
fi
echo "  ✅ python3: $(python3 --version)"

if ! python3 -c "import playwright" 2>/dev/null; then
    echo "❌ playwright не установлен"
    echo "   Установите: pip3 install playwright && python3 -m playwright install chromium"
    exit 1
fi
echo "  ✅ playwright: установлен"

if [ ! -f "index.html" ]; then
    echo "❌ index.html не найден в $SCRIPT_DIR"
    exit 1
fi
echo "  ✅ index.html: найден ($(wc -c < index.html) bytes)"

echo ""
echo "🚀 Запуск Playwright тестов..."
echo "--------------------------------------------"

# Запускаем тесты
python3 playwright_tests.py 2>&1 | tee test_results.log

# Проверяем результат
if grep -q "ВСЕ ТЕСТЫ ПРОЙДЕНЫ" test_results.log; then
    echo ""
    echo "============================================"
    echo "🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ!"
    echo "============================================"
    exit 0
else
    echo ""
    echo "============================================"
    echo "💥 ЕСТЬ ПРОВАЛЕННЫЕ ТЕСТЫ"
    echo "============================================"
    echo "Подробности в: test_results.log"
    exit 1
fi
