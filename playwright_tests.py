#!/usr/bin/env python3
"""
Playwright тесты для лендинга AI Agent Setup
Проверяет: навигацию, адаптив, XSS, JS ошибки, доступность
"""

import subprocess
import sys
import time
import os
import signal

# Проверяем что playwright установлен
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    print("❌ Playwright не установлен. Установите: pip3 install playwright && python3 -m playwright install chromium")
    sys.exit(1)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_FILE = os.path.join(BASE_DIR, "index.html")
RESULTS = []

def log_result(category, test_name, passed, detail=""):
    status = "✅ PASS" if passed else "❌ FAIL"
    entry = f"{status} [{category}] {test_name}"
    if detail:
        entry += f"\n       → {detail}"
    RESULTS.append(entry)
    print(entry)

def log_warn(category, test_name, detail=""):
    entry = f"⚠️  WARN [{category}] {test_name}"
    if detail:
        entry += f"\n       → {detail}"
    RESULTS.append(entry)
    print(entry)

# Запускаем локальный HTTP сервер
print("=" * 60)
print("🚀 Запуск тестов для AI Agent Setup Landing")
print("=" * 60)
print()

server_process = subprocess.Popen(
    [sys.executable, "-m", "http.server", "8765"],
    cwd=BASE_DIR,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL
)
time.sleep(1)  # Ждём запуска сервера

BASE_URL = "http://localhost:8765/index.html"

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox'])

        # ============================================
        # ТЕСТ 1: Структура и навигация
        # ============================================
        print("📋 Тест 1: Структура и навигация")
        print("-" * 40)
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.goto(BASE_URL)
        page.wait_for_timeout(2000)

        # Проверяем title
        title = page.title()
        has_title = "AI Agent Setup" in title
        log_result("Навигация", "Заголовок страницы", has_title,
                   f"Ожидали 'AI Agent Setup', получили: '{title}'")

        # Проверяем наличие всех секций
        sections = {
            'hero': '#hero',
            'services': '#services',
            'advantages': '#features',
            'pricing': '#pricing',
            'faq': '#faq',
            'contacts': '#contact'
        }
        for name, selector in sections.items():
            el = page.query_selector(selector)
            log_result("Навигация", f"Секция #{name}", el is not None,
                       f"Селектор {selector}: {'найден' if el else 'НЕ найден'}")

        # Проверяем якорные ссылки
        nav_links = page.query_selector_all('nav a[href^="#"]')
        for link in nav_links:
            href = link.get_attribute('href')
            if href and href.startswith('#'):
                target_id = href.split('#')[-1] if '#' in href else ''
                if target_id:
                    target = page.query_selector(f'#{target_id}')
                    log_result("Навигация", f"Якорь → #{target_id}", target is not None)

        page.close()

        # ============================================
        # ТЕСТ 2: Адаптивность
        # ============================================
        print()
        print("📱 Тест 2: Адаптивность")
        print("-" * 40)

        viewports = [
            ("Mobile", 375, 812),
            ("Tablet", 768, 1024),
            ("Desktop", 1440, 900)
        ]

        for vp_name, vp_width, vp_height in viewports:
            page = browser.new_page(viewport={'width': vp_width, 'height': vp_height})
            page.goto(BASE_URL)
            page.wait_for_timeout(1500)

            # Проверяем горизонтальный скролл
            scroll_width = page.evaluate('document.body.scrollWidth')
            client_width = page.evaluate('document.documentElement.clientWidth')
            no_hscroll = scroll_width <= client_width + 2  # +2px на погрешность
            log_result("Адаптив", f"{vp_name} ({vp_width}x{vp_height}) — нет горизонтального скролла",
                       no_hscroll,
                       f"body.scrollWidth={scroll_width}, viewport={client_width}")

            # На mobile проверяем бургер-меню
            if vp_name == "Mobile":
                burger = page.query_selector('#burger')
                log_result("Адаптив", "Бургер-меню на mobile", burger is not None)
            elif vp_name == "Desktop":
                # На desktop навигация должна быть видна
                nav_links_el = page.query_selector('.nav-links')
                if nav_links_el:
                    is_visible = page.evaluate('getComputedStyle(document.querySelector(".nav-links")).display', nav_links_el)
                    log_result("Адаптив", "Навигация видна на desktop", is_visible != 'none')

            page.close()

        # ============================================
        # ТЕСТ 3: XSS безопасность
        # ============================================
        print()
        print("🔒 Тест 3: XSS безопасность")
        print("-" * 40)

        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.goto(BASE_URL)
        page.wait_for_timeout(2000)

        # Перехватываем dialog (alert/confirm)
        dialog_triggered = {'value': False}
        def handle_dialog(dialog):
            dialog_triggered['value'] = True
            dialog.dismiss()

        page.on('dialog', handle_dialog)

        # XSS payloads
        xss_payloads = {
            'name': '<img src=x onerror=alert(1)>',
            'email': '" onclick="alert(1)',
            'message': "<script>alert('xss')</script>"
        }

        # Заполняем форму XSS-пейлоадами
        page.fill('#name', xss_payloads['name'])
        page.fill('#email', xss_payloads['email'])
        page.fill('#message', xss_payloads['message'])
        page.select_option('#service', 'audit')

        # Отправляем форму
        page.click('button[type="submit"]')
        page.wait_for_timeout(1000)

        # Проверяем что alert НЕ сработал
        log_result("XSS", "alert() не сработал при XSS вводе", not dialog_triggered['value'],
                   "alert сработал!" if dialog_triggered['value'] else "alert не вызван ✅")

        # Проверяем что в DOM нет вставленных script тегов из ввода
        scripts_injected = page.evaluate('''
            () => {
                const all = document.querySelectorAll('script');
                const suspicious = [];
                all.forEach(s => {
                    if (s.textContent.includes('alert') || s.textContent.includes('xss')) {
                        suspicious.push(s.textContent.substring(0, 100));
                    }
                });
                return suspicious;
            }
        ''')
        log_result("XSS", "Нет инъекции script тегов в DOM", len(scripts_injected) == 0,
                   f"Найдено подозрительных script: {scripts_injected}" if scripts_injected else "Инъекций не обнаружено ✅")

        # Проверяем что нет onerror/onload атрибутов в пользовательском выводе
        event_handlers = page.evaluate('''
            () => {
                const all = document.querySelectorAll('[onerror], [onclick], [onload]');
                const suspicious = [];
                all.forEach(el => {
                    if (el.closest('#contactForm') || el.closest('.contact')) {
                        suspicious.push(el.tagName + '.' + el.className);
                    }
                });
                return suspicious;
            }
        ''')
        log_result("XSS", "Нет event handler инъекций в форме", len(event_handlers) == 0,
                   f"Найдены: {event_handlers}" if event_handlers else "Инъекций не обнаружено ✅")

        page.close()

        # ============================================
        # ТЕСТ 4: JavaScript ошибки
        # ============================================
        print()
        print("🐛 Тест 4: JavaScript ошибки")
        print("-" * 40)

        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        js_errors = []

        def handle_console(msg):
            if msg.type == 'error':
                js_errors.append(msg.text)

        page.on('console', handle_console)
        page.goto(BASE_URL)
        page.wait_for_timeout(3000)  # Ждём выполнения всего JS

        log_result("JS", "Нет console.error при загрузке", len(js_errors) == 0,
                   f"Ошибки: {js_errors}" if js_errors else "Ошибок нет ✅")

        # Проверяем аккордеон FAQ
        first_faq = page.query_selector('.faq-question')
        if first_faq:
            first_faq.click()
            page.wait_for_timeout(500)
            active_item = page.query_selector('.faq-item.active')
            log_result("JS", "FAQ аккордеон раскрывается по клику", active_item is not None)

            # Кликаем ещё раз — должен закрыться
            first_faq.click()
            page.wait_for_timeout(500)
            active_after = page.query_selector('.faq-item.active')
            log_result("JS", "FAQ аккордеон закрывается по повторному клику", active_after is None)
        else:
            log_result("JS", "FAQ аккордеон найден", False, "Элементы .faq-question не найдены")

        page.close()

        # ============================================
        # ТЕСТ 5: Доступность (a11y)
        # ============================================
        print()
        print("♿ Тест 5: Доступность (a11y)")
        print("-" * 40)

        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.goto(BASE_URL)
        page.wait_for_timeout(2000)

        # Проверяем label для каждого input
        inputs = page.query_selector_all('input, textarea, select')
        for inp in inputs:
            inp_id = inp.get_attribute('id')
            if inp_id:
                label = page.query_selector(f'label[for="{inp_id}"]')
                log_result("a11y", f"Label для #{inp_id}", label is not None)

        # Проверяем aria-label на кнопках
        buttons = page.query_selector_all('button')
        for btn in buttons:
            has_text = bool(btn.text_content().strip())
            has_aria = btn.get_attribute('aria-label') is not None
            log_result("a11y", f"Кнопка имеет текст или aria-label", has_text or has_aria,
                       f"Текст: '{btn.text_content().strip()[:30]}', aria-label: {btn.get_attribute('aria-label')}")

        # Проверяем что нет белого текста на белом фоне
        contrast_issues = page.evaluate('''
            () => {
                const issues = [];
                const elements = document.querySelectorAll('h1,h2,h3,h4,h5,p,span,a,button,label');
                elements.forEach(el => {
                    const style = window.getComputedStyle(el);
                    const color = style.color;
                    const bg = style.backgroundColor;
                    // Проверяем белый на белом
                    if ((color.includes('255, 255, 255') || color.includes('#fff') || color.includes('#ffffff')) &&
                        (bg.includes('255, 255, 255') || bg.includes('#fff') || bg.includes('#ffffff') || bg === 'rgba(0, 0, 0, 0)')) {
                        issues.push(el.tagName + ': ' + el.textContent.substring(0, 50));
                    }
                });
                return issues;
            }
        ''')
        log_result("a11y", "Нет белого текста на белом фоне", len(contrast_issues) == 0,
                   f"Проблемы: {contrast_issues}" if contrast_issues else "Проблем не обнаружено ✅")

        page.close()
        browser.close()

finally:
    # Останавливаем HTTP сервер
    server_process.terminate()
    server_process.wait(timeout=5)

# ============================================
# ИТОГ
# ============================================
print()
print("=" * 60)
print("📊 ИТОГОВЫЙ ОТЧЁТ")
print("=" * 60)

passed = sum(1 for r in RESULTS if "✅ PASS" in r)
failed = sum(1 for r in RESULTS if "❌ FAIL" in r)
warns = sum(1 for r in RESULTS if "⚠️  WARN" in r)

for r in RESULTS:
    print(r)

print()
print(f"Всего: {len(RESULTS)} тестов | ✅ {passed} | ❌ {failed} | ⚠️ {warns}")
if failed == 0:
    print("🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
else:
    print(f"💥 {failed} тестов провалено")

# Сохраняем результат в файл
log_path = os.path.join(BASE_DIR, "test_results.log")
with open(log_path, 'w', encoding='utf-8') as f:
    f.write("AI Agent Setup — Результаты тестов\n")
    f.write("=" * 60 + "\n\n")
    for r in RESULTS:
        f.write(r + "\n")
    f.write(f"\nВсего: {len(RESULTS)} тестов | ✅ {passed} | ❌ {failed} | ⚠️ {warns}\n")
    if failed == 0:
        f.write("ВСЕ ТЕСТЫ ПРОЙДЕНЫ!\n")
    else:
        f.write(f"{failed} тестов провалено\n")

print(f"\n📄 Результат сохранён: {log_path}")
