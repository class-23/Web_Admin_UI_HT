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

# ============================================================
# 专家系统操作类型
# ============================================================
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

# Phase 3：下载签发结果
DOWNLOAD_RESULT_GRANTED = 'granted'
DOWNLOAD_RESULT_REJECTED = 'rejected'
DOWNLOAD_RESULT_EXPIRED = 'expired'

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
