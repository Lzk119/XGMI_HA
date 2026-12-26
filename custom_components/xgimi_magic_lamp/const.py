DOMAIN = "xgimi_magic_lamp"

CONF_MOBILE = "mobile"
CONF_SN = "sn"
CONF_IP = "ip"
CONF_MAC = "mac"
CONF_OPEN_ID = "open_id"
CONF_TOKEN = "token"
CONF_ACCESS_TOKEN = "access_token"
CONF_REFRESH_TOKEN = "refresh_token"

MODES = {
    0: "自定义",
    1: "节律光",
    5: "阅读",
    6: "日光",
    7: "放松",
    10: "观影",
}
MODE_BY_NAME = {v: k for k, v in MODES.items()}

# colorTemperature device value range (verified 1..5 accepted; UI max appears 10)
CT_MIN_VALUE = 1
CT_MAX_VALUE = 10
CT_MIN_KELVIN = 2800
CT_MAX_KELVIN = 6000

CONF_VOICE_FALLBACK = "voice_fallback"
CONF_VOICE_DELAY = "voice_fallback_delay"
CONF_POLL_INTERVAL = "poll_interval"
