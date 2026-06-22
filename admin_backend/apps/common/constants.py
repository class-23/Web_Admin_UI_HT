"""
公共常量定义。
"""

# ============================================================
# 设备状态映射
# ============================================================
STATUS_LABELS = {
    'online': '在线',
    'offline': '离线',
    'unknown': '未知',
}

STATUS_COLORS = {
    'online': '#22C55E',
    'offline': '#EF4444',
    'unknown': '#F59E0B',
}

# ============================================================
# 管理员操作类型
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

# 设备状态可选值（前端下拉与后端校验共用）
DEVICE_STATUS_CHOICES = [
    ('registered', '已注册'),
    ('online', '在线'),
    ('offline', '离线'),
    ('unknown', '未知'),
]

# ============================================================
# 角色常量
# ============================================================
ROLE_SUPER_ADMIN = "role_super_admin"
ROLE_ADMIN = "role_adm_3k9p"
ROLE_REGULAR = "role_usr_8f7d"

ROLE_LABEL_MAP = {
    ROLE_REGULAR: "普通用户",
    ROLE_ADMIN: "管理员",
    ROLE_SUPER_ADMIN: "超级管理员",
}
