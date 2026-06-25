"""
鍏叡甯搁噺瀹氫箟銆?"""

# ============================================================
# 璁惧鐘舵€佹槧灏?# ============================================================
STATUS_LABELS = {
    'online': '鍦ㄧ嚎',
    'offline': '绂荤嚎',
    'unknown': '鏈煡',
}

STATUS_COLORS = {
    'online': '#22C55E',
    'offline': '#EF4444',
    'unknown': '#F59E0B',
}

# ============================================================
# 绠＄悊鍛樻搷浣滅被鍨?# ============================================================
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

# 璁惧鐘舵€佸彲閫夊€硷紙鍓嶇涓嬫媺涓庡悗绔牎楠屽叡鐢級
DEVICE_STATUS_CHOICES = [
    ('registered', '宸叉敞鍐?),
    ('online', '鍦ㄧ嚎'),
    ('offline', '绂荤嚎'),
    ('unknown', '鏈煡'),
]

# ============================================================
# 瑙掕壊甯搁噺
# ============================================================
ROLE_SUPER_ADMIN = "role_super_admin"
ROLE_ADMIN = "role_adm_3k9p"
ROLE_REGULAR = "role_usr_8f7d"

ROLE_LABEL_MAP = {
    ROLE_REGULAR: "鏅€氱敤鎴?,
    ROLE_ADMIN: "绠＄悊鍛?,
    ROLE_SUPER_ADMIN: "瓒呯骇绠＄悊鍛?,
}
