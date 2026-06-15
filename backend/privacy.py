import re

# Regex patterns for common sensitive data
EMAIL_REGEX = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
PHONE_REGEX = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
API_KEY_REGEX = r'(sk-[a-zA-Z0-9]{20,}|AIzaSy[a-zA-Z0-9-_]{33})' # Catches OpenAI & Google keys

def mask_pii(text: str) -> tuple[str, dict]:
    """
    Scans input text and replaces sensitive data with trackable placeholders.
    Returns the masked text and a mapping dictionary to restore it later.
    """
    pii_mapping = {}
    masked_text = text

    # 1. Mask Emails
    emails = re.findall(EMAIL_REGEX, masked_text)
    for idx, email in enumerate(emails):
        placeholder = f"[REDACTED_EMAIL_{idx}]"
        pii_mapping[placeholder] = email
        masked_text = masked_text.replace(email, placeholder)

    # 2. Mask Phone Numbers
    phones = re.findall(PHONE_REGEX, masked_text)
    for idx, phone in enumerate(phones):
        placeholder = f"[REDACTED_PHONE_{idx}]"
        pii_mapping[placeholder] = phone
        masked_text = masked_text.replace(phone, placeholder)

    # 3. Mask API Keys
    api_keys = re.findall(API_KEY_REGEX, masked_text)
    for idx, key in enumerate(api_keys):
        placeholder = f"[REDACTED_KEY_{idx}]"
        pii_mapping[placeholder] = key
        masked_text = masked_text.replace(key, placeholder)

    return masked_text, pii_mapping


def unmask_text(text: str, pii_mapping: dict) -> str:
    """
    Replaces redacted placeholders back with their original sensitive values.
    """
    unmasked_text = text
    for placeholder, original_value in pii_mapping.items():
        unmasked_text = unmasked_text.replace(placeholder, original_value)
    return unmasked_text