from dataclasses import dataclass


@dataclass(frozen=True)
class AuthorizedOperation:
    name: str
    accepted: bool
    owner_confirmed: bool
    official_tool_confirmed: bool

    @property
    def allowed(self) -> bool:
        return self.accepted and self.owner_confirmed and self.official_tool_confirmed

    @property
    def rejection_reason(self) -> str:
        if not self.accepted:
            return "İşlem için açık onay verilmedi."
        if not self.owner_confirmed:
            return "Cihaz sahipliği veya yetki doğrulanmadı."
        if not self.official_tool_confirmed:
            return "Üretici tarafından desteklenen resmi araç kullanılmadı."
        return ""
