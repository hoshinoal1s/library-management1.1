# utils/excel_handler.py
"""
Excel文件处理工具
"""
import sys
import os

# 添加项目根目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)  # 项目根目录
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from database import get_db_connection
import pandas as pd
from io import BytesIO
import logging

logger = logging.getLogger(__name__)

def import_books_from_excel(df):
    """从Excel导入图书数据"""
    required_columns = ['ISBN', '书名', '作者', '分类', '数量']

    result = {
        'success': False,
        'imported': 0,
        'updated': 0,
        'errors': []
    }

    # 检查必要列
    missing_cols = [col for col in required_columns if col not in df.columns]
    if missing_cols:
        result['errors'].append(f"缺少必要列: {missing_cols}")
        return result

    # 处理数据
    for idx, row in df.iterrows():
        try:
            book_data = {
                'isbn': str(row['ISBN']).strip(),
                'title': str(row['书名']).strip(),
                'author': str(row['作者']).strip(),
                'category': str(row['分类']).strip(),
                'total_count': int(row['数量']),
                'available_count': int(row['数量']),
                'publisher': str(row.get('出版社', '')).strip(),
                'price': float(row.get('单价', 0)) if pd.notna(row.get('单价')) else 0.0,
                'source': str(row.get('来源', '购买')).strip(),
                'location': str(row.get('存放位置', '')).strip(),
                'description': str(row.get('简介', '')).strip()
            }

            # 验证数据
            if not book_data['isbn']:
                result['errors'].append(f"第{idx+2}行: ISBN不能为空")
                continue

            if not book_data['title']:
                result['errors'].append(f"第{idx+2}行: 书名不能为空")
                continue

            # 保存到数据库
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # 检查是否已存在
                cursor.execute("SELECT id, total_count FROM books WHERE isbn = ?",
                              (book_data['isbn'],))
                existing = cursor.fetchone()

                if existing:
                    # 更新库存
                    new_total = existing['total_count'] + book_data['total_count']
                    cursor.execute('''
                    UPDATE books 
                    SET total_count = ?, 
                        available_count = available_count + ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    ''', (new_total, book_data['total_count'], existing['id']))
                    result['updated'] += 1
                else:
                    # 插入新记录
                    cursor.execute('''
                    INSERT INTO books 
                    (isbn, title, author, publisher, category, price, 
                     total_count, available_count, source, location, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', tuple(book_data.values()))
                    result['imported'] += 1

                conn.commit()

        except Exception as e:
            result['errors'].append(f"第{idx+2}行处理失败: {str(e)}")
            logger.error(f"导入第{idx+2}行失败: {e}")

    result['success'] = True
    return result

def export_books_to_excel(df=None, template=False):
    """导出图书数据到Excel"""
    if template:
        # 生成模板
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='图书数据')
        return output.getvalue()

    # 导出实际数据
    with get_db_connection() as conn:
        query = '''
        SELECT 
            isbn as ISBN,
            title as 书名,
            author as 作者,
            publisher as 出版社,
            category as 分类,
            price as 单价,
            total_count as 总数量,
            available_count as 可借数量,
            source as 来源,
            location as 存放位置,
            monthly_borrow_count as 本月借阅,
            total_borrow_count as 累计借阅
        FROM books
        ORDER BY category, title
        '''

        df = pd.read_sql(query, conn)

        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='图书数据')

        return output.getvalue()

def export_users_to_excel():
    """导出用户数据到Excel"""
    with get_db_connection() as conn:
        query = '''
        SELECT 
            username as 用户名,
            real_name as 真实姓名,
            department as 部门,
            union_position as 工会职务,
            phone as 手机号,
            CASE is_admin WHEN 1 THEN '是' ELSE '否' END as 是否管理员,
            CASE is_active WHEN 1 THEN '正常' ELSE '禁用' END as 账户状态,
            created_at as 注册时间,
            last_login as 最后登录
        FROM users
        ORDER BY created_at DESC
        '''

        df = pd.read_sql(query, conn)

        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='用户数据')

        return output.getvalue()