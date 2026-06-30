"""
Common constants.
"""

# ============================================================
# Device status labels
# ============================================================
STATUS_LABELS = {
    'online': 'Online',
    'offline': 'Offline',
    'unknown': 'Unknown',
    'registered': 'Registered',
}

STATUS_COLORS = {
    'online': '#22C55E',
    'offline': '#EF4444',
    'unknown': '#F59E0B',
    'registered': '#3B82F6',
}

# ============================================================
# Admin operation types
# ============================================================
OPERATION_LOGIN = 'LOGIN'
OPERATION_LOGOUT = 'LOGOUT'
OPERATION_CHANGE_ROLE = 'CHANGE_ROLE'
OPERATION_ADD_VERSION = 'ADD_VERSION'
OPERATION_UPDATE_VERSION = 'UPDATE_VERSION'
OPERATION_DELETE_VERSION = 'DELETE_VERSION'
OPERATION_VIEW_USERS = 'VIEW_USERS'
OPERATION_VIEW_USER_DETAIL = 'VIEW_USER_DETAIL'
OPERATION_VIEW_VERSIONS = 'VIEW_VERSIONS'
OPERATION_VIEW_DASHBOARD = 'VIEW_DASHBOARD'
OPERATION_ADD_DEVICE = 'ADD_DEVICE'
OPERATION_UPDATE_DEVICE = 'UPDATE_DEVICE'
OPERATION_DELETE_DEVICE = 'DELETE_DEVICE'

# Expert system operation types (Phase 1/3/4)
OPERATION_VIEW_EXPERTS = 'VIEW_EXPERTS'
OPERATION_VIEW_EXPERT_DETAIL = 'VIEW_EXPERT_DETAIL'
OPERATION_VIEW_EXPERT_VERSIONS = 'VIEW_EXPERT_VERSIONS'
OPERATION_CREATE_EXPERT = 'CREATE_EXPERT'
OPERATION_UPDATE_EXPERT = 'UPDATE_EXPERT'
OPERATION_ARCHIVE_EXPERT = 'ARCHIVE_EXPERT'
OPERATION_CREATE_EXPERT_VERSION = 'CREATE_EXPERT_VERSION'
OPERATION_UPDATE_EXPERT_VERSION = 'UPDATE_EXPERT_VERSION'
OPERATION_PUBLISH_EXPERT_VERSION = 'PUBLISH_EXPERT_VERSION'
OPERATION_UNPUBLISH_EXPERT_VERSION = 'UNPUBLISH_EXPERT_VERSION'
OPERATION_REQUEST_UPLOAD_URL = 'REQUEST_UPLOAD_URL'
OPERATION_CONFIRM_UPLOAD = 'CONFIRM_UPLOAD'
OPERATION_DOWNLOAD_EXPERT_VERSION = 'DOWNLOAD_EXPERT_VERSION'
OPERATION_FETCH_EXPERT_MANIFEST = 'FETCH_EXPERT_MANIFEST'

# Expert download decision codes (returned by signed-URL gate)
DOWNLOAD_RESULT_GRANTED = 'granted'
DOWNLOAD_RESULT_REJECTED = 'rejected'

# Device status choices (shared by frontend dropdown and backend validation)
DEVICE_STATUS_CHOICES = [
    ('registered', 'Registered'),
    ('online', 'Online'),
    ('offline', 'Offline'),
    ('unknown', 'Unknown'),
]

# ============================================================
# Role constants
# ============================================================
ROLE_SUPER_ADMIN = "role_super_admin"
ROLE_ADMIN = "role_adm_3k9p"
ROLE_REGULAR = "role_usr_8f7d"

ROLE_LABEL_MAP = {
    ROLE_REGULAR: "Regular User",
    ROLE_ADMIN: "Admin",
    ROLE_SUPER_ADMIN: "Super Admin",
}
