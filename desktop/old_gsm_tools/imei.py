from dataclasses import dataclass


@dataclass(frozen=True)
class ImeiValidation:
    valid: bool
    normalized: str
    message: str


def validate_imei(value: str) -> ImeiValidation:
    normalized = value.strip().replace("-", "").replace(" ", "")
    if not normalized.isdigit():
        return ImeiValidation(False, normalized, "IMEI yalnızca rakamlardan oluşmalıdır.")
    if len(normalized) != 15:
        return ImeiValidation(False, normalized, "IMEI 15 haneli olmalıdır.")

    checksum = 0
    for index, character in enumerate(normalized):
        digit = int(character)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit

    if checksum % 10 != 0:
        return ImeiValidation(False, normalized, "IMEI Luhn kontrol toplamı geçersiz.")
    return ImeiValidation(True, normalized, "IMEI biçimi ve kontrol toplamı geçerli.")
