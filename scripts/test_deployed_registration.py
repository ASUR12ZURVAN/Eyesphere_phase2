"""Create two synthetic patient accounts and two session requests per account.

Set RUN_DEPLOYED_TEST to True only for the isolated test deployment. Each run
creates two persistent accounts and four pending session-request records.
"""

import re
import secrets
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


BASE_URL = "https://eyesphere-phase2.onrender.com"
RUN_DEPLOYED_TEST = True
SESSION_REQUESTS_PER_ACCOUNT = 2
MAX_SESSION_REQUESTS_PER_ACCOUNT = 3


def is_registration_response(response):
    return (
        response.url.endswith("/patient/api/register/")
        and response.request.method == "POST"
    )


def is_login_response(response):
    return (
        response.url.endswith("/patient/api/login/")
        and response.request.method == "POST"
    )


def require_success(response, operation):
    if response.status != 200:
        raise RuntimeError(
            f"{operation} failed (HTTP {response.status}): {response.text()}"
        )


def create_test_patient(account_number):
    suffix = secrets.token_hex(4)
    return {
        "name": f"Automated QA Patient {account_number}-{suffix}",
        "phone_number": f"9{secrets.randbelow(10**9):09d}",
        "age": "35",
        "gender": "other",
        "company_name": f"QA Test Company {account_number}-{suffix}",
        "designation": "Test Participant",
        "cmp_type": "cmp2",
        "address": "Synthetic test data; no real patient information",
        "password": f"Qa!{secrets.token_urlsafe(16)}",
    }


def create_session_requests(page, account_number):
    for request_number in range(SESSION_REQUESTS_PER_ACCOUNT):
        result = page.evaluate(
            """async () => {
                const response = await fetch('/patient/api/request-session/', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({})
                });
                return { status: response.status, body: await response.json() };
            }"""
        )
        if result["status"] != 200 or result["body"].get("status") != "success":
            raise RuntimeError(
                f"Session request {request_number + 1} for account "
                f"{account_number}/2 failed: {result}"
            )
        print(
            f"PASS: created session request {request_number + 1}/"
            f"{SESSION_REQUESTS_PER_ACCOUNT} for account {account_number}/2."
        )


def run_account_workflow(browser, account_number):
    patient = create_test_patient(account_number)
    context = browser.new_context()
    page = context.new_page()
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

        with page.expect_response(is_registration_response) as registration:
            page.locator("#registerBtn").click()
        if registration.value.status != 201:
            raise RuntimeError(
                "Account creation failed "
                f"(HTTP {registration.value.status}): {registration.value.text()}"
            )
        patient_id = registration.value.json().get("patient_id")
        print(
            f"PASS: created account {account_number}/2 "
            f"(Patient ID: {patient_id})."
        )

        expect(page).to_have_url(re.compile(r"/patient/api/login/?$"))
        page.locator("#phone_number").fill(patient["phone_number"])
        page.locator("#password").fill(patient["password"])
        with page.expect_response(is_login_response) as login:
            page.locator("#loginBtn").click()
        require_success(login.value, "Patient login")
        expect(page).to_have_url(re.compile(r"/patient/?$"))
        print(f"PASS: logged into account {account_number}/2.")

        create_session_requests(page, account_number)
    finally:
        context.close()


def main():
    parsed_url = urlsplit(BASE_URL)
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "eyesphere-phase2.onrender.com"
    ):
        raise SystemExit("Refusing to run: BASE_URL must be the specified HTTPS host.")

    if not 2 <= SESSION_REQUESTS_PER_ACCOUNT <= MAX_SESSION_REQUESTS_PER_ACCOUNT:
        raise ValueError(
            f"SESSION_REQUESTS_PER_ACCOUNT must be between 2 and "
            f"{MAX_SESSION_REQUESTS_PER_ACCOUNT}."
        )

    if not RUN_DEPLOYED_TEST:
        print(
            "Dry run: verify this is an isolated test deployment, then "
            "set RUN_DEPLOYED_TEST = True."
        )
        return

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for account_number in (1, 2):
                run_account_workflow(browser, account_number)
        finally:
            browser.close()

    total_requests = 2 * SESSION_REQUESTS_PER_ACCOUNT
    print(
        f"Workflow complete: two accounts and {total_requests} "
        "pending session requests created."
    )


if __name__ == "__main__":
    main()
