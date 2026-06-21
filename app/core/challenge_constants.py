from typing import Literal

AUTH_TP_TEXT = 1
AUTH_TP_IMAGE = 2
AUTH_TP_VIDEO = 3

AUTH_TYPES: tuple[int, ...] = (AUTH_TP_TEXT, AUTH_TP_IMAGE, AUTH_TP_VIDEO)

AuthTp = Literal[1, 2, 3]
RequiredYn = Literal["Y", "N"]

AUTH_TP_LABELS: dict[int, str] = {
    AUTH_TP_TEXT: "text",
    AUTH_TP_IMAGE: "image",
    AUTH_TP_VIDEO: "video",
}
