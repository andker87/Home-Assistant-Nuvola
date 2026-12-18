DOMAIN = "nuvola"
NAME = "Nuvola Madisoft"
BASE_URL = "https://nuvola.madisoft.it"
API_BASE = BASE_URL + "/api-studente/v1"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_AUTH = "auth"  # "password" (predefinito) oppure "spid"
AUTH_PASSWORD = "password"
AUTH_SPID = "spid"
CONF_REFRESH_TOKEN = "refresh_token"  # solo per l'accesso SPID/CIE
CONF_COOKIE = "cookie"  # usato solo nel modulo, mai salvato
CONF_STUDENT_IDS = "student_ids"
CONF_BOARD_DOCUMENTS = "board_documents"
CONF_STUDENT_ID = "student_id"  # legacy key for migration
CONF_STUDENT_NAME = "student_name"  # legacy key for migration

MAX_STUDENTS = 5
UPDATE_INTERVAL_MINUTES = 10
REQUEST_TIMEOUT = 30
CONF_HIDDEN_SUBJECTS = "hidden_subjects"  # materie da non mostrare nelle lezioni
CONF_HOMEWORK_DAYS = "homework_days"
DEFAULT_HOMEWORK_DAYS = 30
MIN_HOMEWORK_DAYS = 14
MAX_HOMEWORK_DAYS = 90
MAX_RANGE_DAYS = 16  # Nuvola rifiuta gli intervalli di date più lunghi
BOARD_PAGE_SIZE = 200  # una pagina di documenti: tutti insieme in una sola richiesta
BOARD_FETCH_CAP = 1000  # tetto di sicurezza per bacheca
DEFAULT_BOARD_DOCUMENTS = 25
MIN_BOARD_DOCUMENTS = 10
MAX_BOARD_DOCUMENTS = 200
LESSON_DAYS = 5  # oggi e i 4 giorni precedenti

# Allegati: scaricati solo se l'utente lo sceglie nelle opzioni (spento di default).
CONF_DOWNLOAD_ATTACHMENTS = "download_attachments"
CONF_DOWNLOAD_LOGGED = "download_logged_documents"  # documenti che registrano la lettura
ATTACHMENTS_FOLDER = "nuvola"  # dentro la cartella media di Home Assistant
ATTACHMENT_KEEP_DAYS = 7  # poi i file si cancellano
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024

PLATFORMS = ["sensor", "binary_sensor", "calendar", "event"]

ATTR_STUDENT_ID = "student_id"
ATTR_STUDENT_NAME = "student_name"
ATTR_CLASS = "classe"
ATTR_SCHOOL = "scuola"
ATTR_PERIOD = "periodo"
ATTR_VOTES = "voti"
ATTR_SUBJECTS = "materie"
ATTR_HOMEWORK = "compiti"
ATTR_ABSENCES = "assenze"
ATTR_NOTES = "note"
ATTR_EVENTS = "eventi"
ATTR_LESSONS = "lezioni"
