"""
数据库连接和初始化模块
确保能正确创建初始管理员账户
"""
import sqlite3
from sqlite3 import Error
import logging
import os
import hashlib
from contextlib import contextmanager
import streamlit as st

# 配置日志
logger = logging.getLogger(__name__)

# ==================== 全局配置 ====================
# 使用固定的盐值，确保哈希一致
PASSWORD_SALT = "library_management_system_2024_fixed_salt"
# 管理员初始账户信息
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"
ADMIN_REAL_NAME = "系统管理员"
ADMIN_DEPARTMENT = "信息技术部"
ADMIN_PHONE = "13800138000"

# ==================== 工具函数 ====================
# 确保有相同的哈希函数
# database.py 中的哈希函数
def hash_password(password: str) -> str:
    """哈希密码函数（与auth.py保持一致）"""
    salt = "library_management_system_2024_fixed_salt"
    password_with_salt = password + salt
    return hashlib.sha256(password_with_salt.encode()).hexdigest()

def get_admin_password_hash():
    """获取管理员密码的哈希值"""
    return hash_password(ADMIN_PASSWORD)

# ==================== 数据库连接 ====================
def create_connection(db_file="data/library.db"):
    """创建数据库连接"""
    # 确保data目录存在
    os.makedirs(os.path.dirname(db_file), exist_ok=True)

    conn = None
    try:
        conn = sqlite3.connect(db_file)
        conn.row_factory = sqlite3.Row  # 返回字典形式
        logger.info(f"成功连接到数据库: {db_file}")
        return conn
    except Error as e:
        logger.error(f"数据库连接失败: {e}")
        return None

@contextmanager
def get_db_connection():
    """数据库连接上下文管理器"""
    conn = create_connection()
    try:
        yield conn
    finally:
        if conn:
            conn.close()

# ==================== 数据库初始化 ====================
def create_tables(conn):
    """创建所有表"""
    cursor = conn.cursor()

    # 1. 用户表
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

    # 2. 图书表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        isbn TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        publisher TEXT,
        category TEXT NOT NULL,
        price REAL DEFAULT 0.0,
        total_count INTEGER DEFAULT 1,
        available_count INTEGER DEFAULT 1,
        source TEXT CHECK(source IN ('购买', '接受捐赠', '其他')) DEFAULT '购买',
        location TEXT,
        description TEXT,
        monthly_borrow_count INTEGER DEFAULT 0,
        total_borrow_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 3. 借阅记录表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS borrow_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        book_id INTEGER NOT NULL,
        borrow_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        due_time TIMESTAMP,
        return_time TIMESTAMP,
        status TEXT CHECK(status IN ('待审核', '借阅中', '已归还', '超期', '已取消')) DEFAULT '待审核',
        admin_approver_id INTEGER,
        notes TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (book_id) REFERENCES books(id),
        FOREIGN KEY (admin_approver_id) REFERENCES users(id)
    )
    ''')

    # 4. 评论表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        book_id INTEGER NOT NULL,
        content TEXT NOT NULL,
        rating INTEGER CHECK(rating >= 1 AND rating <= 5),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (book_id) REFERENCES books(id)
    )
    ''')

    # 5. 系统日志表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS system_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT NOT NULL,
        module TEXT NOT NULL,
        details TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')

    logger.info("数据表创建完成")

def create_indexes(conn):
    """创建索引以提高查询性能"""
    cursor = conn.cursor()

    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_books_category ON books(category)",
        "CREATE INDEX IF NOT EXISTS idx_books_isbn ON books(isbn)",
        "CREATE INDEX IF NOT EXISTS idx_borrow_user ON borrow_records(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_borrow_book ON borrow_records(book_id)",
        "CREATE INDEX IF NOT EXISTS idx_borrow_status ON borrow_records(status)",
        "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
        "CREATE INDEX IF NOT EXISTS idx_comments_book ON comments(book_id)"
    ]

    for index_sql in indexes:
        cursor.execute(index_sql)

    logger.info("索引创建完成")


def create_or_update_admin(conn):
    """创建或更新管理员账户 - 只在首次运行时创建，不覆盖现有密码"""
    cursor = conn.cursor()

    # 检查admin用户是否存在
    cursor.execute("SELECT id, password_hash FROM users WHERE username = ?", (ADMIN_USERNAME,))
    admin_user = cursor.fetchone()

    if admin_user:
        # admin用户已存在 - 只确保管理员标志正确，不修改密码
        admin_id = admin_user['id']

        # 确保管理员标志正确
        cursor.execute('''
        UPDATE users 
        SET is_admin = 1, 
            is_active = 1,
            real_name = ?,
            department = ?,
            phone = ?
        WHERE id = ?
        ''', (ADMIN_REAL_NAME, ADMIN_DEPARTMENT, ADMIN_PHONE, admin_id))

        logger.info(f"管理员账户 {ADMIN_USERNAME} 已存在，状态已确认（不修改密码）")
        print(f"🔧 管理员账户已存在，保持现有密码不变")
    else:
        # 创建新的管理员账户（第一次运行）
        admin_password_hash = get_admin_password_hash()

        cursor.execute('''
        INSERT INTO users 
        (username, password_hash, real_name, department, phone, is_admin, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (ADMIN_USERNAME, admin_password_hash, ADMIN_REAL_NAME,
              ADMIN_DEPARTMENT, ADMIN_PHONE, 1, 1))

        logger.info(f"创建新的管理员账户: {ADMIN_USERNAME}")
        print(f"✅ 首次运行：创建管理员账户: {ADMIN_USERNAME}/{ADMIN_PASSWORD}")
        print(f"   初始密码哈希: {admin_password_hash[:20]}...")
        print(f"   💡 请登录后立即修改密码！")

    # 确保没有其他用户被错误标记为管理员
    cursor.execute('''
    UPDATE users 
    SET is_admin = 0 
    WHERE username != ? AND is_admin = 1
    ''', (ADMIN_USERNAME,))

    conn.commit()

def add_sample_data(conn):
    """添加示例数据（仅用于测试）"""
    cursor = conn.cursor()

    # 检查是否有图书数据
    cursor.execute("SELECT COUNT(*) FROM books")
    book_count = cursor.fetchone()[0]

    if book_count == 0:
        # 添加一些示例图书
        sample_books = [
            ('9787302123456', 'Python编程从入门到实践', 'Eric Matthes', '清华大学出版社', '计算机', 89.00, 5, 5, '购买', 'A区1排', 'Python入门经典教材'),
            ('9787115480132', '流畅的Python', 'Luciano Ramalho', '人民邮电出版社', '计算机', 128.00, 3, 3, '购买', 'A区2排', 'Python进阶必读'),
            ('9787020139597', '活着', '余华', '作家出版社', '文学', 39.00, 10, 10, '购买', 'B区1排', '中国当代文学经典'),
            ('9787506365437', '平凡的世界', '路遥', '北京十月文艺出版社', '文学', 138.00, 8, 8, '购买', 'B区2排', '茅盾文学奖获奖作品'),
            ('9787508684036', '经济学原理', 'N. Gregory Mankiw', '北京大学出版社', '经济', 98.00, 6, 6, '购买', 'C区1排', '经济学经典教材')
        ]

        for book in sample_books:
            cursor.execute('''
            INSERT OR IGNORE INTO books 
            (isbn, title, author, publisher, category, price, total_count, available_count, source, location, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', book)

        logger.info(f"添加了 {len(sample_books)} 本示例图书")
        print(f"📚 添加了 {len(sample_books)} 本示例图书")

def init_database():
    """初始化数据库"""
    print("=" * 50)
    print("📦 初始化数据库...")
    print("=" * 50)

    conn = create_connection()
    if conn is not None:
        try:
            # 创建所有表
            create_tables(conn)

            # 创建索引
            create_indexes(conn)

            # 创建或更新管理员账户
            create_or_update_admin(conn)

            # 添加示例数据（可选）
            add_sample_data(conn)

            # 验证管理员账户
            cursor = conn.cursor()
            cursor.execute('''
            SELECT username, real_name, is_admin, is_active 
            FROM users 
            WHERE username = ?
            ''', (ADMIN_USERNAME,))

            admin_info = cursor.fetchone()
            if admin_info:
                print(f"""
✅ 数据库初始化成功！

管理员账户信息：
- 用户名: {admin_info['username']}
- 真实姓名: {admin_info['real_name']}
- 初始密码: {ADMIN_PASSWORD}
- 管理员权限: {'是' if admin_info['is_admin'] else '否'}
- 账户状态: {'激活' if admin_info['is_active'] else '禁用'}

💡 请使用以上信息登录系统，登录后请立即修改密码！
                """)
            else:
                print("❌ 管理员账户创建失败！")

            conn.commit()
            logger.info("数据库初始化完成")

        except Error as e:
            logger.error(f"数据库初始化失败: {e}")
            print(f"❌ 数据库初始化失败: {e}")
            conn.rollback()
        finally:
            conn.close()
    else:
        logger.error("无法连接到数据库")
        print("❌ 无法连接到数据库")

    print("=" * 50)

# ==================== 辅助函数 ====================
def check_admin_exists():
    """检查管理员账户是否存在"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT COUNT(*) as count 
        FROM users 
        WHERE username = ? AND is_admin = 1 AND is_active = 1
        ''', (ADMIN_USERNAME,))
        result = cursor.fetchone()
        return result['count'] > 0

def get_admin_info():
    """获取管理员账户信息"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
        SELECT username, real_name, department, phone, created_at 
        FROM users 
        WHERE username = ? AND is_admin = 1
        ''', (ADMIN_USERNAME,))
        return cursor.fetchone()

def reset_admin_password(new_password):
    """重置管理员密码"""
    with get_db_connection() as conn:
        cursor = conn.cursor()

        # 验证当前是管理员操作
        new_hash = hash_password(new_password)

        cursor.execute('''
        UPDATE users 
        SET password_hash = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE username = ? AND is_admin = 1
        ''', (new_hash, ADMIN_USERNAME))

        conn.commit()
        return cursor.rowcount > 0

# ==================== 测试函数 ====================
def test_database():
    """测试数据库功能"""
    print("\n🔍 测试数据库功能...")

    # 测试连接
    conn = create_connection()
    if conn:
        print("✅ 数据库连接正常")
        conn.close()
    else:
        print("❌ 数据库连接失败")
        return

    # 测试哈希函数
    test_password = "admin123"
    hash1 = hash_password(test_password)
    hash2 = hash_password(test_password)

    if hash1 == hash2:
        print(f"✅ 哈希函数一致: {hash1[:20]}...")
    else:
        print(f"❌ 哈希函数不一致")

    # 检查管理员账户
    if check_admin_exists():
        print("✅ 管理员账户存在")
        admin_info = get_admin_info()
        if admin_info:
            print(f"   用户名: {admin_info['username']}")
            print(f"   真实姓名: {admin_info['real_name']}")
    else:
        print("❌ 管理员账户不存在")

# ==================== 主程序 ====================
if __name__ == "__main__":
    # 直接运行此文件时初始化数据库
    init_database()
    test_database()