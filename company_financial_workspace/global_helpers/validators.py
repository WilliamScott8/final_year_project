from email_validator import validate_email, EmailNotValidError
from phonenumbers import parse, is_valid_number, region_code_for_number, NumberParseException

def validate_email_address(email: str) -> bool:
    try:
        validate_email(email, check_deliverability=True)
    except EmailNotValidError:
        return False
    return True

# UK or EU Number Only
def validate_phone_number(phone_number: str, defaut_region: str | None = "GB") -> bool:
    # ISO 3166-1 alpha-2 codes
    UK_REGIONS = {"GB"}
    EU_REGIONS = {
        "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU",
        "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
    ALLOWED_REGIONS = UK_REGIONS | EU_REGIONS

    try:
        number = parse(phone_number, defaut_region)
    except NumberParseException:
        return False

    if not is_valid_number(number):
        return False

    return region_code_for_number(number) in ALLOWED_REGIONS
