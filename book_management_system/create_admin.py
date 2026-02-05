# create_admin.py
import sqlite3
import hashlib
import os


def create_admin_user():
    """创建管理员用户"""

    # 确保data目录存在
    os.makedirs('data', exist_ok=True)

    # 连接到数据库
    conn = sqlite3.connect('data/library.db')
    cursor = conn.cursor()

    # 创建表（如果不存在）
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        real_name TEXT NOT NULL,
        department TEXT NOT NULL,
        union_position TEXT,
        phone TEXT NOT NULL,
        is_admin BOOLEAN DEFAULT 0,
        is_active BOOLEAN DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_login TIMESTAMP
    )
    ''')

    # 哈希密码
    def hash_password(password):
        salt = "library_system_salt"
        return hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000).hex()

    # 检查是否已存在
    cursor.execute("SELECT id FROM users WHERE username = 'admin'")
    if cursor.fetchone():
        print("管理员账号已存在")

        # 更新密码
        new_hash = hash_password('admin123')
        cursor.execute('''
        UPDATE users SET password_hash = ? WHERE username = 'admin'
        ''', (new_hash,))
        print("管理员密码已更新为: admin123")
    else:
        # 创建新管理员
        password_hash = hash_password('admin123')
        cursor.execute('''
        INSERT INTO users 
        (username, password_hash, real_name, department, phone, is_admin)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', ('admin', password_hash, '系统管理员', '信息技术部', '13800138000', 1))
        print("管理员账号创建成功")
        print("用户名: admin")
        print("密码: admin123")

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_admin_user()