"""Create one synthetic patient account against a local Django instance only.

Run from the ``phase2`` directory after starting the development server:

    python manage.py runserver 127.0.0.1:8000
    python ..\\scripts\\test_patient_registration.py

This leaves one account and patient record in the local database. It refuses
non-loopback hosts and intentionally leaves email blank to avoid sending mail.
"""

import re
import secrets
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


BASE_URL = "http://127.0.0.1:8000"
ALLOWED_HOSTS = {"localhost", "127.0.0.1", "::1"}


def main() -> None:
    parsed_url = urlsplit(BASE_URL)
    if parsed_url.scheme not in {"http", "https"} or parsed_url.hostname not in ALLOWED_HOSTS:
        raise SystemExit("Refusing to run: BASE_URL must use localhost or a loopback IP.")

    suffix = secrets.token_hex(4)
    patient = {
        "name": f"Local QA Patient {suffix}",
        "phone_number": f"9{secrets.randbelow(10**9):09d}",
        "age": "35",
        "gender": "other",
        "company_name": f"Local QA Company {suffix}",
        "designation": "Test Participant",
        "cmp_type": "cmp2",
        "address": "Synthetic test address; no real patient data",
        "password": f"Qa!{secrets.token_urlsafe(16)}",
    }

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.on("dialog", lambda dialog: dialog.accept())
        try:
            page.goto(f"{BASE_URL}/patient/api/register/")
            expect(page.locator("#registerForm")).to_be_visible()

            page.locator("#name").fill(patient["name"])
            page.locator("#phone_number").fill(patient["phone_number"])
            page.locator("#age").fill(patient["age"])
            page.locator("#gender").select_option(patient["gender"])
            page.locator("#email").fill("")
            page.locator("#address").fill(patient["address"])
            page.locator("#password").fill(patient["password"])
            page.locator("#confirm_password").fill(patient["password"])

            page.locator('input[name="login_type"][value="corporate"]').check()
            page.locator("#company_name").fill(patient["company_name"])
            page.locator("#designation").fill(patient["designation"])
            page.locator('input[name="is_cmp_patient"][value="yes"]').check()
            page.locator("#cmp_type").select_option(patient["cmp_type"])

            with page.expect_response(
                lambda response: response.url.endswith("/patient/api/register/")
                and response.request.method == "POST"
            ) as registration_response:
                page.locator("#registerBtn").click()

            response = registration_response.value
            if response.status != 201:
                raise RuntimeError(
                    f"Patient registration failed (HTTP {response.status}): "
                    f"{response.text()}"
                )

            result = response.json()
            expect(page).to_have_url(re.compile(r"/patient/api/login/?$"))
            print(
                "PASS: created one local synthetic patient account "
                f"({result['patient_id']})."
            )
        finally:
            browser.close()


if __name__ == "__main__":
    main()
