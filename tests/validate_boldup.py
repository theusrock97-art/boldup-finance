#!/usr/bin/env python3
"""
Comprehensive E2E production & pre-publish validation suite for BoldUp Finance V0.1.0.
Usage: python3 validate_boldup.py <BASE_URL> [--screenshot-dir <DIR>]
"""
import json
import os
import sys
import tempfile
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

BASE_URL = sys.argv[1]
SCREENSHOT_DIR = None
if "--screenshot-dir" in sys.argv:
    idx = sys.argv.index("--screenshot-dir")
    SCREENSHOT_DIR = sys.argv[idx + 1]
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)

ORIGIN = f"{urlparse(BASE_URL).scheme}://{urlparse(BASE_URL).netloc}"

results = {}

def record(name, passed, details):
    results[name] = {"passed": passed, "details": details}
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}: {details}")

def read_idb(page, db_name):
    return page.evaluate("""async (dbName) => {
        const dbs = indexedDB.databases ? await indexedDB.databases() : [];
        const exists = dbs.some(d => d.name === dbName);
        if (!exists) return { exists: false, databases: dbs };
        return await new Promise((res, rej) => {
            const req = indexedDB.open(dbName, 1);
            req.onsuccess = () => {
                const db = req.result;
                if (!db.objectStoreNames.contains('boldup_store')) {
                    db.close();
                    return res({ exists: true, noStore: true });
                }
                const tx = db.transaction('boldup_store', 'readonly');
                const store = tx.objectStore('boldup_store');
                const g1 = store.get('dataset_payload');
                const g2 = store.get('app_settings');
                tx.oncomplete = () => {
                    db.close();
                    res({ exists: true, databases: dbs, payload: g1.result, settings: g2.result });
                };
                tx.onerror = () => { db.close(); rej(tx.error); };
            };
            req.onerror = () => rej(req.error);
        });
    }""", db_name)

def snap(page, name):
    if SCREENSHOT_DIR:
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, f"{name}.png"), full_page=False)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    page = ctx.new_page()

    console_errors = []
    page_errors = []
    failed_requests = []
    external_requests = []

    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    page.on("requestfailed", lambda r: failed_requests.append(f"{r.url} ({r.failure})"))
    page.on("request", lambda r: (
        external_requests.append(r.url)
        if not r.url.startswith(ORIGIN) and not r.url.startswith("data:") and not r.url.startswith("blob:")
        else None
    ))

    # ------------------------------------------------------------------
    # 1. FULL LOAD & NO INFINITE INITIALIZATION
    # ------------------------------------------------------------------
    resp = page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
    page.wait_for_selector("text=BoldUp Finance", timeout=10000)
    page.wait_for_timeout(1200)
    boot_diag_present = page.locator("#boldup-boot-diag").count() > 0
    boot_status_present = page.locator("#boldup-boot-status").count() > 0
    snap(page, "01_initial_empty_dashboard")

    load_ok = (resp.status == 200 and not boot_diag_present and not boot_status_present and not page_errors and not console_errors)
    record("1_boot_and_load", load_ok, {
        "http_status": resp.status,
        "boot_diag_present": boot_diag_present,
        "boot_status_stuck": boot_status_present,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "failed_requests": failed_requests,
    })

    # ------------------------------------------------------------------
    # 2. INITIAL EMPTY DATABASE
    # ------------------------------------------------------------------
    real_init = read_idb(page, "boldup-finance-real-v1")
    ds = (real_init.get("payload") or {}).get("plainDataset") or {}
    empty_ok = (
        real_init.get("exists")
        and real_init.get("payload", {}).get("encrypted") is False
        and len(ds.get("accounts", [])) == 0
        and len(ds.get("transactions", [])) == 0
        and len(ds.get("transfers", [])) == 0
        and len(ds.get("creditCards", [])) == 0
        and len(ds.get("cardPurchases", [])) == 0
        and len(ds.get("debts", [])) == 0
        and len(ds.get("goals", [])) == 0
    )
    record("2_empty_initial_db", empty_ok, {
        "db_exists": real_init.get("exists"),
        "schemaVersion": ds.get("schemaVersion"),
        "counts": {k: len(ds.get(k, [])) for k in ["accounts", "transactions", "transfers", "creditCards", "cardPurchases", "debts", "goals", "categories", "operations"]}
    })

    # ------------------------------------------------------------------
    # 3. PWA MANIFEST & SERVICE WORKER
    # ------------------------------------------------------------------
    sw_info = page.evaluate("""async () => {
        const reg = await navigator.serviceWorker.ready;
        const manifestLink = document.querySelector('link[rel="manifest"]')?.href;
        const mRes = manifestLink ? await fetch(manifestLink) : null;
        const manifest = mRes && mRes.ok ? await mRes.json() : null;
        const cacheKeys = await caches.keys();
        const cacheCount = cacheKeys.length ? (await (await caches.open(cacheKeys[0])).keys()).length : 0;
        return {
            scope: reg.scope,
            activeState: reg.active?.state,
            scriptURL: reg.active?.scriptURL,
            caches: cacheKeys,
            cachedAssetsCount: cacheCount,
            manifestDisplay: manifest?.display,
            manifestStartUrl: manifest?.start_url,
            manifestScope: manifest?.scope,
            manifestIconsCount: manifest?.icons?.length || 0,
        };
    }""")
    pwa_ok = (
        sw_info["activeState"] == "activated"
        and sw_info["scope"].endswith("/boldup-finance/")
        and sw_info["manifestDisplay"] == "standalone"
        and sw_info["cachedAssetsCount"] >= 30
    )
    record("3_pwa_and_service_worker", pwa_ok, sw_info)

    # ------------------------------------------------------------------
    # 4. DEMO MODE ISOLATION
    # ------------------------------------------------------------------
    page.get_by_role("button", name="Ajustes e Segurança").first.click()
    page.wait_for_timeout(400)
    page.get_by_role("button", name="Ativar Modo Demonstração").click()
    page.wait_for_timeout(1000)
    snap(page, "02_demo_mode_active")

    demo_db = read_idb(page, "boldup-finance-demo-v1")
    real_during_demo = read_idb(page, "boldup-finance-real-v1")
    demo_ds = (demo_db.get("payload") or {}).get("plainDataset") or {}
    real_ds_check = (real_during_demo.get("payload") or {}).get("plainDataset") or {}

    # Exit demo mode
    page.get_by_role("button", name="Ajustes e Segurança").first.click()
    page.wait_for_timeout(300)
    # Find button to exit demo mode
    exit_demo_btn = page.get_by_role("button", name="Voltar para Meus Dados Reais").first
    exit_demo_btn.click()
    page.wait_for_timeout(1000)

    real_after_demo = read_idb(page, "boldup-finance-real-v1")
    real_after_ds = (real_after_demo.get("payload") or {}).get("plainDataset") or {}

    demo_ok = (
        demo_db.get("exists")
        and len(demo_ds.get("accounts", [])) > 0
        and len(demo_ds.get("transactions", [])) > 0
        and len(real_ds_check.get("accounts", [])) == 0
        and len(real_ds_check.get("transactions", [])) == 0
        and len(real_after_ds.get("accounts", [])) == 0
        and len(real_after_ds.get("transactions", [])) == 0
    )
    record("4_demo_mode_isolation", demo_ok, {
        "demo_db_accounts": len(demo_ds.get("accounts", [])),
        "demo_db_transactions": len(demo_ds.get("transactions", [])),
        "real_db_accounts_during_demo": len(real_ds_check.get("accounts", [])),
        "real_db_accounts_after_exit": len(real_after_ds.get("accounts", [])),
    })

    # ------------------------------------------------------------------
    # 5. FINANCIAL CALCULATIONS & NO DOUBLE COUNTING (VIA REAL UI)
    # ------------------------------------------------------------------
    def newacc(name, cents=None):
        page.get_by_role("button", name="Contas e Carteiras").first.click()
        page.wait_for_timeout(300)
        page.get_by_role("button", name="Nova Conta").click()
        page.wait_for_timeout(300)
        m = page.locator(".modal-panel")
        m.locator("input.input").first.fill(name)
        if cents:
            m.locator("input[inputmode='numeric']").fill(str(cents))
        m.get_by_role("button", name="Salvar Conta").click()
        page.wait_for_timeout(500)
    newacc("Conta Teste A", 500000)
    newacc("Conta Teste B")

    # Transfer R$ 500,00 A -> B
    page.get_by_role("button", name="Transferir").first.click()
    page.wait_for_timeout(300)
    m = page.locator(".modal-panel")
    m.locator("select").nth(0).select_option(label="Conta Teste A")
    m.locator("select").nth(1).select_option(label="Conta Teste B")
    m.locator("input[inputmode='numeric']").first.fill("50000")
    m.locator("button[type='submit']").click()
    page.wait_for_timeout(500)

    # Income R$ 3.000,00 (paid) via Extrato > Receita
    page.get_by_role("button", name="Extrato").first.click()
    page.wait_for_timeout(300)
    page.get_by_role("button", name="Receita", exact=True).click()
    page.wait_for_timeout(400)
    m = page.locator(".modal-panel").last
    m.locator("#tx-desc").fill("Receita Ficticia Teste")
    m.locator("#tx-val").fill("300000")
    m.locator("#tx-acc").select_option(label="Conta Teste A")
    m.locator("button[type='submit']").click()
    page.wait_for_timeout(600)

    # Cash expense R$ 1.000,00 (paid)
    page.get_by_role("button", name="Novo Lançamento").first.click()
    page.wait_for_timeout(400)
    m = page.locator(".modal-panel").last
    m.locator("#tx-desc").fill("Despesa Caixa Teste")
    m.locator("#tx-val").fill("100000")
    m.locator("#tx-acc").select_option(label="Conta Teste A")
    m.locator("button[type='submit']").click()
    page.wait_for_timeout(600)

    # Credit card (defaults: closing 20, due 27; today 15/12 -> Dec invoice)
    page.get_by_role("button", name="Cartões de Crédito").first.click()
    page.wait_for_timeout(300)
    page.get_by_role("button", name="Novo Cartão").click()
    page.wait_for_timeout(300)
    m = page.locator(".modal-panel")
    m.locator("input.input").first.fill("Cartao Teste")
    m.locator("input[inputmode='numeric']").fill("400000")
    m.get_by_role("button", name="Salvar Cartão").click()
    page.wait_for_timeout(500)

    # Card purchase R$ 600,00 in 3x
    page.get_by_role("button", name="Compra no Cartão").first.click()
    page.wait_for_timeout(400)
    m = page.locator(".modal-panel")
    m.locator("input.input").first.fill("Compra Parcelada Teste")
    m.locator("input[inputmode='numeric']").fill("60000")
    m.locator("input[type='number']").fill("3")
    page.wait_for_timeout(200)
    m.locator("button[type='submit']").click()
    page.wait_for_timeout(700)

    # Check Dashboard BEFORE paying invoice
    page.get_by_role("button", name="Início").first.click()
    page.wait_for_timeout(500)
    dash_before_pay = page.locator("main").inner_text()
    snap(page, "03_dashboard_before_invoice_payment")

    # H) Pay current invoice (R$ 200,00) from Conta Teste A
    page.get_by_role("button", name="Cartões de Crédito").first.click()
    page.wait_for_timeout(500)
    page.get_by_role("button", name="Pagar Fatura").first.click()
    page.wait_for_timeout(400)
    modal = page.locator(".modal-panel")
    modal.locator("button[type='submit']").click()
    page.wait_for_timeout(600)

    # Inspect Dashboard AFTER paying invoice + verify exact cents via IndexedDB + app math
    page.get_by_role("button", name="Início").first.click()
    page.wait_for_timeout(500)
    dash_after_pay = page.locator("main").inner_text()
    snap(page, "04_dashboard_after_invoice_payment")

    # Verify exact state in IndexedDB & compute expected balances independently
    idb_calc = read_idb(page, "boldup-finance-real-v1")
    cds = idb_calc["payload"]["plainDataset"]

    # Expected:
    # Account A: 500000 (init) - 50000 (transfer out) + 300000 (income) - 100000 (cash exp) - 20000 (invoice pay) = 630000 (R$ 6.300,00)
    # Account B: 0 (init) + 50000 (transfer in) = 50000 (R$ 500,00)
    # Total balance: 680000 (R$ 6.800,00)
    # Card purchase: 60000 in 3x -> 3 installments of 20000 each
    # Invoice payment: 1 payment of 20000
    # Remaining card obligations: 60000 - 20000 = 40000 (R$ 400,00)
    # Net worth: 680000 - 40000 = 640000 (R$ 6.400,00)
    # Competence monthly expense (current month): 100000 (cash) + 20000 (installment 1/3) = 120000 (R$ 1.200,00) — NOT 140000!
    # Cash flow result: 300000 (inc) - 100000 (cash exp) - 20000 (inv pay) = 180000 (R$ 1.800,00)
    # Verify Dashboard displays R$ 6.800,00 (total balance), R$ 3.000,00 (income), R$ 1.200,00 (competence expense), R$ 6.400,00 (net worth)
    calc_checks = {
        "accounts_count": len(cds["accounts"]),
        "transfers_count": len(cds["transfers"]),
        "transactions_count": len(cds["transactions"]),
        "cardPurchases_count": len(cds["cardPurchases"]),
        "cardInstallments_count": len(cds["cardInstallments"]),
        "installment_amounts": [x["amountCents"] for x in cds["cardInstallments"]],
        "invoicePayments_count": len(cds["invoicePayments"]),
        "invoicePayment_amount": cds["invoicePayments"][0]["amountCents"] if cds["invoicePayments"] else None,
        "ui_before_pay_has_7000": "7.000,00" in dash_before_pay,
        "ui_after_pay_has_6800": "6.800,00" in dash_after_pay,
        "ui_has_income_3000": "3.000,00" in dash_after_pay,
        "ui_has_competence_expense_1200": "1.200,00" in dash_after_pay,
        "ui_no_double_count_1400": "1.400,00" not in dash_after_pay,
        "ui_has_net_worth_6400": "6.400,00" in dash_after_pay,
        "ui_has_result_1800": "1.800,00" in dash_after_pay,
    }
    calc_ok = (
        calc_checks["accounts_count"] == 2
        and calc_checks["transfers_count"] == 1
        and calc_checks["transactions_count"] == 2
        and calc_checks["cardInstallments_count"] == 3
        and calc_checks["installment_amounts"] == [20000, 20000, 20000]
        and calc_checks["invoicePayment_amount"] == 20000
        and calc_checks["ui_before_pay_has_7000"]
        and calc_checks["ui_after_pay_has_6800"]
        and calc_checks["ui_has_income_3000"]
        and calc_checks["ui_has_competence_expense_1200"]
        and calc_checks["ui_no_double_count_1400"]
        and calc_checks["ui_has_net_worth_6400"]
        and calc_checks["ui_has_result_1800"]
    )
    record("5_financial_calculations_no_double_count", calc_ok, calc_checks)

    # ------------------------------------------------------------------
    # 6. PERSISTENCE ACROSS RELOAD
    # ------------------------------------------------------------------
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(1200)
    dash_after_reload = page.locator("main").inner_text()
    persist_ok = ("6.800,00" in dash_after_reload and "1.200,00" in dash_after_reload)
    record("6_indexeddb_persistence_reload", persist_ok, {
        "balance_6800_persisted": "6.800,00" in dash_after_reload,
        "expense_1200_persisted": "1.200,00" in dash_after_reload,
    })

    # ------------------------------------------------------------------
    # 7. BACKUP & RESTORE JSON (PLAIN + ENCRYPTED AES-256-GCM)
    # ------------------------------------------------------------------
    page.get_by_role("button", name="Backup e Restauração").first.click()
    page.wait_for_timeout(400)

    # Export Plain JSON
    with page.expect_download() as dl_plain_info:
        page.get_by_role("button", name="Exportar JSON sem criptografia").click()
    dl_plain = dl_plain_info.value
    plain_path = os.path.join(tempfile.gettempdir(), dl_plain.suggested_filename)
    dl_plain.save_as(plain_path)
    with open(plain_path, "r", encoding="utf-8") as f:
        plain_json = json.load(f)

    # Export Encrypted JSON (AES-256-GCM)
    enc_pw = "BoldUp!Teste2026#Safe"
    pw_inputs = page.locator("main input[type='password']")
    pw_inputs.nth(0).fill(enc_pw)
    pw_inputs.nth(1).fill(enc_pw)
    with page.expect_download() as dl_enc_info:
        page.get_by_role("button", name="Exportar Backup Criptografado").click()
    dl_enc = dl_enc_info.value
    enc_path = os.path.join(tempfile.gettempdir(), dl_enc.suggested_filename)
    dl_enc.save_as(enc_path)
    with open(enc_path, "r", encoding="utf-8") as f:
        enc_json = json.load(f)

    # Delete an account or clear DB to prove restore brings everything back
    page.evaluate("""async () => {
        await new Promise((res, rej) => {
            const req = indexedDB.deleteDatabase('boldup-finance-real-v1');
            req.onsuccess = res; req.onerror = rej; req.onblocked = res;
        });
    }""")
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(1200)
    empty_after_wipe = len((read_idb(page, "boldup-finance-real-v1")["payload"]["plainDataset"])["accounts"]) == 0

    # Restore from ENCRYPTED backup
    page.get_by_role("button", name="Backup e Restauração").first.click()
    page.wait_for_timeout(400)
    page.locator("main input[type='file']").set_input_files(enc_path)
    page.wait_for_timeout(400)
    # Enter decryption password in the restore card
    restore_pw = page.locator("input[placeholder*='senha'], input[type='password']").last
    restore_pw.fill(enc_pw)
    page.get_by_role("button", name="Descriptografar e Pré-visualizar").click()
    page.wait_for_timeout(800)
    # Click full restore button
    page.get_by_role("button", name="Substituir todos os dados").click()
    page.wait_for_timeout(400)
    # Confirm modal if present
    confirm_btn = page.get_by_role("button", name="Sim, substituir dados")
    if confirm_btn.count() > 0:
        confirm_btn.first.click()
        page.wait_for_timeout(700)

    restored_enc = read_idb(page, "boldup-finance-real-v1")["payload"]["plainDataset"]

    # Also test restoring PLAIN JSON (merge mode or full replace)
    page.locator("main input[type='file']").set_input_files(plain_path)
    page.wait_for_timeout(400)
    merge_btn = page.locator("button:has-text('Mesclar com dados atuais')").first
    merge_btn.click()
    page.wait_for_timeout(600)
    after_merge = read_idb(page, "boldup-finance-real-v1")["payload"]["plainDataset"]

    backup_ok = (
        plain_json.get("schemaVersion") == 1
        and len(plain_json.get("accounts", [])) == 2
        and enc_json.get("format") == "boldup-finance-encrypted-v1"
        and enc_json.get("algorithm") == "AES-256-GCM"
        and enc_json.get("kdf") == "PBKDF2-SHA256"
        and enc_json.get("iterations") == 210000
        and "Conta Teste A" not in json.dumps(enc_json)
        and empty_after_wipe
        and len(restored_enc.get("accounts", [])) == 2
        and len(restored_enc.get("transactions", [])) == 2
        and len(restored_enc.get("invoicePayments", [])) == 1
        and len(after_merge.get("accounts", [])) == 2  # merge skipped duplicates!
    )
    record("7_backup_and_restore_json", backup_ok, {
        "plain_filename": dl_plain.suggested_filename,
        "enc_filename": dl_enc.suggested_filename,
        "enc_algorithm": enc_json.get("algorithm"),
        "enc_iterations": enc_json.get("iterations"),
        "plaintext_leaked_in_enc": "Conta Teste A" in json.dumps(enc_json),
        "wiped_clean_before_restore": empty_after_wipe,
        "restored_accounts": len(restored_enc.get("accounts", [])),
        "restored_transactions": len(restored_enc.get("transactions", [])),
        "accounts_after_idempotent_merge": len(after_merge.get("accounts", [])),
    })

    # ------------------------------------------------------------------
    # 8. PIN PROTECTION & STORAGE INSPECTION (LIMITATIONS AUDIT)
    # ------------------------------------------------------------------
    page.get_by_role("button", name="Ajustes e Segurança").first.click()
    page.wait_for_timeout(400)
    # Setup PIN = 135790
    pin_section = page.locator("main")
    pin_inputs = pin_section.locator("input[inputmode='numeric']")
    pin_inputs.nth(0).fill("135790")
    if pin_inputs.count() > 1:
        pin_inputs.nth(1).fill("135790")
    page.get_by_role("button", name="Ativar PIN").click()
    page.wait_for_timeout(800)

    # Check raw IndexedDB when ONLY PIN is enabled (no vault encryption yet)
    idb_pin_only = read_idb(page, "boldup-finance-real-v1")
    pin_only_encrypted = idb_pin_only["payload"].get("encrypted")
    pin_only_plaintext_visible = "Conta Teste A" in json.dumps(idb_pin_only["payload"])
    pin_hash_in_settings = bool(idb_pin_only["settings"]["settings"]["pinConfig"].get("hashHex"))
    pin_plaintext_in_settings = "135790" in json.dumps(idb_pin_only)

    # Reload and verify PIN lock screen blocks UI
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(1200)
    lock_screen_visible = page.locator("#lock-secret").is_visible()
    snap(page, "05_pin_lock_screen")

    # Try wrong PIN
    page.locator("#lock-secret").fill("000000")
    page.get_by_role("button", name="Desbloquear").click()
    page.wait_for_timeout(700)
    wrong_pin_rejected = page.locator("[role='alert']").is_visible()

    # Unlock with correct PIN
    page.locator("#lock-secret").fill("135790")
    page.get_by_role("button", name="Desbloquear").click()
    page.wait_for_timeout(800)
    unlocked_ok = page.locator("#lock-secret").count() == 0 and "6.800,00" in page.locator("main").inner_text()

    pin_ok = (
        pin_hash_in_settings
        and not pin_plaintext_in_settings
        and lock_screen_visible
        and wrong_pin_rejected
        and unlocked_ok
    )
    record("8_pin_protection_and_limitations", pin_ok, {
        "pin_hashed_pbkdf2": pin_hash_in_settings,
        "pin_stored_plaintext": pin_plaintext_in_settings,
        "lock_screen_on_reload": lock_screen_visible,
        "wrong_pin_rejected": wrong_pin_rejected,
        "correct_pin_unlocked": unlocked_ok,
        "idb_encrypted_with_pin_only": pin_only_encrypted,
        "idb_plaintext_readable_with_pin_only": pin_only_plaintext_visible,
    })

    # ------------------------------------------------------------------
    # 9. VAULT ENCRYPTION AT REST (AES-256-GCM + PBKDF2-SHA256)
    # ------------------------------------------------------------------
    page.get_by_role("button", name="Ajustes e Segurança").first.click()
    page.wait_for_timeout(400)
    # Find vault encryption password inputs (the password inputs in Settings)
    vault_pw = "Vault#BoldUp2026!Strong"
    vcard = page.get_by_role("button", name="Ativar Criptografia AES-256-GCM").locator("xpath=ancestor::div[contains(@class,'card')][1]")
    vault_inputs = vcard.locator("input[type='password']")
    vault_inputs.nth(0).fill(vault_pw)
    vault_inputs.nth(1).fill(vault_pw)
    page.get_by_role("button", name="Ativar Criptografia AES-256-GCM").click()
    page.wait_for_timeout(1200)

    idb_vault = read_idb(page, "boldup-finance-real-v1")
    vault_payload = idb_vault["payload"]
    vault_encrypted_flag = vault_payload.get("encrypted") is True
    vault_has_ciphertext = bool(vault_payload.get("ciphertextBase64")) and bool(vault_payload.get("ivBase64"))
    vault_no_plain_dataset = "plainDataset" not in vault_payload
    vault_no_plaintext_leak = "Conta Teste A" not in json.dumps(idb_vault) and "Receita Ficticia" not in json.dumps(idb_vault)

    # Reload -> must show Vault Lock Screen first!
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(1200)
    vault_lock_shown = "Cofre Criptografado" in page.inner_text("body")
    snap(page, "06_vault_lock_screen")

    # Wrong vault password rejected
    page.locator("#lock-secret").fill("SenhaErrada123!")
    page.get_by_role("button", name="Desbloquear Cofre").click()
    page.wait_for_timeout(900)
    wrong_vault_rejected = page.locator("[role='alert']").is_visible()

    # Correct vault password decrypts -> then PIN screen shows (since PIN is also enabled!)
    page.locator("#lock-secret").fill(vault_pw)
    page.get_by_role("button", name="Desbloquear Cofre").click()
    page.wait_for_timeout(1000)
    if page.locator("#lock-secret").is_visible():
        page.locator("#lock-secret").fill("135790")
        page.get_by_role("button", name="Desbloquear").click()
        page.wait_for_timeout(800)

    vault_unlocked_data_intact = "6.800,00" in page.locator("main").inner_text()

    vault_ok = (
        vault_encrypted_flag
        and vault_has_ciphertext
        and vault_no_plain_dataset
        and vault_no_plaintext_leak
        and vault_lock_shown
        and wrong_vault_rejected
        and vault_unlocked_data_intact
    )
    record("9_vault_encryption_aes256gcm", vault_ok, {
        "idb_encrypted_flag": vault_encrypted_flag,
        "has_iv_and_ciphertext": vault_has_ciphertext,
        "plainDataset_removed": vault_no_plain_dataset,
        "zero_plaintext_in_idb": vault_no_plaintext_leak,
        "vault_lock_on_reload": vault_lock_shown,
        "wrong_password_rejected": wrong_vault_rejected,
        "data_intact_after_decrypt": vault_unlocked_data_intact,
    })

    # ------------------------------------------------------------------
    # 10. OFFLINE PWA EXECUTION
    # ------------------------------------------------------------------
    ctx.set_offline(True)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(1500)
    offline_loaded = "Cofre Criptografado" in page.inner_text("body")
    # Unlock offline!
    if page.locator("#lock-secret").is_visible():
        page.locator("#lock-secret").fill(vault_pw)
        page.get_by_role("button", name="Desbloquear Cofre").click()
        page.wait_for_timeout(1000)
    if page.locator("#lock-secret").is_visible():
        page.locator("#lock-secret").fill("135790")
        page.get_by_role("button", name="Desbloquear").click()
        page.wait_for_timeout(800)

    offline_body = page.locator("main").inner_text()
    offline_data_ok = "6.800,00" in offline_body and "1.200,00" in offline_body
    snap(page, "07_offline_unlocked_dashboard")
    ctx.set_offline(False)

    record("10_offline_pwa_execution", offline_loaded and offline_data_ok, {
        "offline_boot_from_sw": offline_loaded,
        "offline_decrypt_and_data_ok": offline_data_ok,
    })

    # ------------------------------------------------------------------
    # 11. ZERO EXTERNAL DATA TRANSMISSION
    # ------------------------------------------------------------------
    record("11_zero_external_network", len(external_requests) == 0, {
        "external_requests": external_requests,
        "total_console_errors": len(console_errors),
        "total_page_errors": len(page_errors),
    })

    browser.close()

print("\n=== SUMMARY JSON ===")
print(json.dumps(results, indent=2, ensure_ascii=False))
all_passed = all(v["passed"] for v in results.values())
sys.exit(0 if all_passed else 1)
