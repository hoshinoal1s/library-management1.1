"""
用户认证和权限管理模块
"""
import streamlit as st
import hashlib
import logging
from database import get_db_connection

logger = logging.getLogger(__name__)

class UserAuth:
    def __init__(self):
        self.session_state = st.session_state
        if 'authenticated' not in self.session_state:
            self.session_state.authenticated = False
        if 'user_info' not in self.session_state:
            self.session_state.user_info = None

    def hash_password(self, password):
        """哈希密码 - 必须与database.py保持一致"""
        # 使用与database.py相同的盐值
        salt = "library_management_system_2024_fixed_salt"
        password_with_salt = password + salt
        return hashlib.sha256(password_with_salt.encode()).hexdigest()

    def verify_password(self, password, hashed):
        """验证密码"""
        return self.hash_password(password) == hashed

    def register_user(self, username, password, real_name, department, phone, union_position=""):
        """用户注册"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 检查用户名是否已存在
            cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
            if cursor.fetchone():
                return False, "用户名已存在"

            # 检查手机号是否已注册
            cursor.execute("SELECT id FROM users WHERE phone = ?", (phone,))
            if cursor.fetchone():
                return False, "手机号已注册"

            # 创建用户
            password_hash = self.hash_password(password)
            cursor.execute('''
            INSERT INTO users 
            (username, password_hash, real_name, department, union_position, phone)
            VALUES (?, ?, ?, ?, ?, ?)
            ''', (username, password_hash, real_name, department, union_position, phone))

            conn.commit()
            logger.info(f"新用户注册: {username}")
            return True, "注册成功"

    def login(self, username, password):
        """用户登录"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
            SELECT id, username, password_hash, real_name, department, 
                   is_admin, is_active 
            FROM users WHERE username = ?
            ''', (username,))

            user = cursor.fetchone()

            if not user:
                return False, "用户名或密码错误"

            if not user['is_active']:
                return False, "账户已被禁用"

            if self.verify_password(password, user['password_hash']):
                # 更新最后登录时间
                cursor.execute('''
                UPDATE users SET last_login = CURRENT_TIMESTAMP 
                WHERE id = ?
                ''', (user['id'],))
                conn.commit()

                # 存储用户信息到session
                self.session_state.authenticated = True
                self.session_state.user_info = {
                    'id': user['id'],
                    'username': user['username'],
                    'real_name': user['real_name'],
                    'department': user['department'],
                    'is_admin': bool(user['is_admin'])
                }

                # 记录登录日志
                self.log_action(user['id'], 'login', 'auth', '用户登录')

                return True, "登录成功"
            else:
                return False, "用户名或密码错误"

    def logout(self):
        """用户退出"""
        if self.session_state.user_info:
            self.log_action(self.session_state.user_info['id'], 'logout', 'auth', '用户退出')

        self.session_state.authenticated = False
        self.session_state.user_info = None

    def change_password(self, user_id, old_password, new_password):
        """修改密码"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 获取当前用户的密码哈希
            cursor.execute('SELECT password_hash FROM users WHERE id = ?', (user_id,))
            user = cursor.fetchone()

            if not user:
                return False, "用户不存在"

            # 验证原密码
            if not self.verify_password(old_password, user['password_hash']):
                return False, "原密码错误"

            # 更新为新密码
            new_hash = self.hash_password(new_password)
            cursor.execute('''
            UPDATE users SET password_hash = ? WHERE id = ?
            ''', (new_hash, user_id))

            conn.commit()

            # 记录日志
            self.log_action(user_id, 'change_password', 'auth', '修改密码')

            return True, "密码修改成功"

    def log_action(self, user_id, action, module, details):
        """记录系统日志"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
            INSERT INTO system_logs (user_id, action, module, details)
            VALUES (?, ?, ?, ?)
            ''', (user_id, action, module, details))
            conn.commit()

    def is_authenticated(self):
        """检查是否已认证"""
        return self.session_state.get('authenticated', False)

    def get_user_info(self):
        """获取用户信息"""
        return self.session_state.get('user_info')

    def is_admin(self):
        """检查是否为管理员"""
        user_info = self.get_user_info()
        return user_info and user_info.get('is_admin', False)