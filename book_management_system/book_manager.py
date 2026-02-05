"""
图书管理功能
"""
import streamlit as st
import pandas as pd
from database import get_db_connection
from auth import UserAuth
from utils.excel_handler import import_books_from_excel, export_books_to_excel
import time


class BookManager:
    def __init__(self):
        self.auth = UserAuth()

    def show_book_list(self):
        """显示图书列表页面"""
        st.title("📚 图书浏览")

        # ============ 第一步：检查是否需要显示评论页面 ============
        # 处理发表评论页面
        if 'show_comment_for_book' in st.session_state:
            book_id = st.session_state['show_comment_for_book']
            book_title = st.session_state.get('comment_book_title', '')

            try:
                from comment_manager import CommentManager
                comment_mgr = CommentManager()

                # 显示返回按钮和评论表单
                if st.button("← 返回图书列表", type="secondary"):
                    del st.session_state['show_comment_for_book']
                    if 'comment_book_title' in st.session_state:
                        del st.session_state['comment_book_title']
                    st.rerun()

                st.subheader(f"💬 评论《{book_title}》")
                comment_mgr.show_add_comment_form(book_id, book_title)
                return
            except ImportError:
                st.error("评论模块加载失败，请检查comment_manager.py是否存在")
                if st.button("返回图书列表"):
                    del st.session_state['show_comment_for_book']
                    st.rerun()
                return

        # 处理查看评论页面
        if 'view_comments_for_book' in st.session_state:
            book_id = st.session_state['view_comments_for_book']
            book_title = st.session_state.get('view_book_title', '')

            try:
                from comment_manager import CommentManager
                comment_mgr = CommentManager()

                # 显示返回按钮
                if st.button("← 返回图书列表", type="secondary"):
                    del st.session_state['view_comments_for_book']
                    if 'view_book_title' in st.session_state:
                        del st.session_state['view_book_title']
                    st.rerun()

                st.subheader(f"📖 《{book_title}》的评论")

                # 显示评论
                comment_mgr.show_book_comments(book_id)

                # 添加评论按钮
                if st.button("📝 我要评论", type="primary"):
                    st.session_state['show_comment_for_book'] = book_id
                    st.session_state['comment_book_title'] = book_title
                    del st.session_state['view_comments_for_book']
                    st.rerun()
                return
            except ImportError:
                st.error("评论模块加载失败")
                if st.button("返回图书列表"):
                    del st.session_state['view_comments_for_book']
                    st.rerun()
                return

        # ============ 第二步：显示正常的图书浏览页面 ============
        # 搜索和筛选
        col1, col2, col3 = st.columns(3)

        with col1:
            search_key = st.text_input("🔍 搜索图书", placeholder="书名、作者、ISBN")

        with col2:
            category = self._get_category_filter()

        with col3:
            status_filter = st.selectbox(
                "状态筛选",
                ["全部", "可借阅", "已借出", "部分可借"]
            )

        # 获取图书列表
        books = self._get_books(search_key, category, status_filter)

        if not books:
            st.info("📭 没有找到符合条件的图书")
            return

        # 显示图书卡片
        st.write(f"📊 找到 {len(books)} 本图书")

        # 使用网格布局显示图书
        cols_per_row = 3

        for i in range(0, len(books), cols_per_row):
            cols = st.columns(cols_per_row)
            row_books = books[i:i + cols_per_row]

            for j, book in enumerate(row_books):
                with cols[j]:
                    self._show_book_card(book)

    def _get_category_filter(self):
        """获取分类筛选器"""
        with get_db_connection() as conn:
            categories = pd.read_sql("SELECT DISTINCT category FROM books ORDER BY category", conn)['category'].tolist()
            return st.selectbox("分类", ["全部"] + categories)

    def _get_books(self, search_key="", category="", status_filter=""):
        """获取图书列表"""
        with get_db_connection() as conn:
            query = "SELECT * FROM books WHERE 1=1"
            params = []

            if search_key:
                query += " AND (title LIKE ? OR author LIKE ? OR isbn LIKE ?)"
                search_param = f"%{search_key}%"
                params.extend([search_param, search_param, search_param])

            if category and category != "全部":
                query += " AND category = ?"
                params.append(category)

            query += " ORDER BY title"

            books = pd.read_sql(query, conn, params=params if params else None)

            # 应用状态筛选
            if status_filter == "可借阅":
                books = books[books['available_count'] > 0]
            elif status_filter == "已借出":
                books = books[books['available_count'] == 0]
            elif status_filter == "部分可借":
                books = books[(books['total_count'] > 1) & (books['available_count'] > 0)]

            return books.to_dict('records')

    def _show_book_card(self, book):
        """显示图书卡片"""
        with st.container():
            # 图书标题（截断过长的标题）
            display_title = book['title'][:30] + "..." if len(book['title']) > 30 else book['title']
            st.markdown(f"#### {display_title}")

            # 基本信息
            st.markdown(f"**作者**: {book['author']}")
            if book['publisher']:
                st.markdown(f"**出版社**: {book['publisher']}")
            st.markdown(f"**ISBN**: `{book['isbn']}`")
            st.markdown(f"**类别**: {book['category']}")

            # 显示状态
            status_info = self._get_book_status_info(book)
            st.markdown(f"**状态**: {status_info['text']}")

            # 显示借阅统计
            col1, col2 = st.columns(2)
            with col1:
                st.metric("本月借阅", book['monthly_borrow_count'])
            with col2:
                st.metric("累计借阅", book['total_borrow_count'])

            # 获取评论数量
            comment_count = self._get_comment_count(book['id'])

            # 操作按钮区域
            st.divider()

            user_info = self.auth.get_user_info()
            if user_info:
                # 创建两行按钮布局
                row1_col1, row1_col2 = st.columns(2)
                row2_col1, row2_col2 = st.columns(2)

                # 第一行：借阅按钮
                with row1_col1:
                    if book['available_count'] > 0:
                        if st.button("📖 借阅", key=f"borrow_{book['id']}",
                                   use_container_width=True, type="primary"):
                            self._borrow_book_request(book['id'], user_info['id'])
                    else:
                        st.button("⛔ 已借完", disabled=True, use_container_width=True)

                # 第一行：查看评论按钮
                with row1_col2:
                    if st.button(f"💬 评论({comment_count})",
                                key=f"view_comments_{book['id']}",
                                use_container_width=True):
                        st.session_state['view_comments_for_book'] = book['id']
                        st.session_state['view_book_title'] = book['title']
                        st.rerun()

                # 第二行：发表评论按钮
                with row2_col1:
                    if st.button("✍️ 我要评论", key=f"add_comment_{book['id']}",
                               use_container_width=True):
                        st.session_state['show_comment_for_book'] = book['id']
                        st.session_state['comment_book_title'] = book['title']
                        st.rerun()

                # 第二行：图书详情按钮
                with row2_col2:
                    if st.button("🔍 详情", key=f"detail_{book['id']}",
                               use_container_width=True):
                        self._show_book_detail(book)
            else:
                st.info("请登录后进行操作")

    def _get_comment_count(self, book_id):
        """获取图书的评论数量"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM comments WHERE book_id = ?", (book_id,))
            result = cursor.fetchone()
            return result[0] if result else 0

    def _get_book_status_info(self, book):
        """获取图书状态信息"""
        if book['available_count'] == 0:
            return {"text": "🔴 已全部借出", "color": "red"}
        elif book['total_count'] == 1:
            return {"text": "🟢 可借阅", "color": "green"}
        else:
            borrowed = book['total_count'] - book['available_count']
            return {
                "text": f"🟡 已借出{borrowed}本，可借{book['available_count']}本",
                "color": "orange"
            }

    def _borrow_book_request(self, book_id, user_id):
        """借阅请求"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 检查是否已有未完成的借阅记录
            cursor.execute('''
            SELECT id FROM borrow_records 
            WHERE user_id = ? AND book_id = ? AND status IN ('待审核', '借阅中')
            ''', (user_id, book_id))

            if cursor.fetchone():
                st.error("您已申请借阅此书，请等待处理")
                return

            # 计算到期时间（30天后）
            from datetime import datetime, timedelta
            due_time = datetime.now() + timedelta(days=30)

            # 创建借阅记录
            cursor.execute('''
            INSERT INTO borrow_records 
            (user_id, book_id, due_time, status)
            VALUES (?, ?, ?, '待审核')
            ''', (user_id, book_id, due_time))

            conn.commit()

            # 记录日志
            self.auth.log_action(user_id, 'borrow_request', 'book', f"申请借阅图书ID: {book_id}")

            st.success("✅ 借阅申请已提交，等待管理员审核")
            time.sleep(1)
            st.rerun()

    def _show_book_detail(self, book):
        """显示图书详情"""
        with st.expander(f"📚 《{book['title']}》详细信息", expanded=True):
            col1, col2 = st.columns(2)

            with col1:
                st.markdown(f"**ISBN**: `{book['isbn']}`")
                st.markdown(f"**作者**: {book['author']}")
                st.markdown(f"**出版社**: {book['publisher']}")
                st.markdown(f"**类别**: {book['category']}")
                st.markdown(f"**单价**: ¥{book['price']:.2f}")

            with col2:
                st.markdown(f"**总数量**: {book['total_count']}本")
                st.markdown(f"**可借数量**: {book['available_count']}本")
                st.markdown(f"**来源**: {book['source']}")

                if book['location']:
                    st.markdown(f"**存放位置**: {book['location']}")

                # 统计信息
                col_stat1, col_stat2 = st.columns(2)
                with col_stat1:
                    st.metric("本月借阅", book['monthly_borrow_count'])
                with col_stat2:
                    st.metric("累计借阅", book['total_borrow_count'])

            if book['description']:
                st.markdown("**简介**:")
                st.info(book['description'])

    def show_add_book_form(self):
        """显示添加图书表单"""
        st.title("➕ 添加新图书")

        with st.form("add_book_form"):
            col1, col2 = st.columns(2)

            with col1:
                isbn = st.text_input("ISBN*", max_chars=20, help="13位ISBN号码")
                title = st.text_input("书名*", max_chars=200)
                author = st.text_input("作者*", max_chars=100)
                publisher = st.text_input("出版社", max_chars=100)
                category = st.text_input("分类*", max_chars=50, help="如：文学、科技、历史等")

            with col2:
                price = st.number_input("单价(元)", min_value=0.0, format="%.2f")
                total_count = st.number_input("数量*", min_value=1, value=1)
                source = st.selectbox("来源", ["购买", "接受捐赠", "其他"])
                location = st.text_input("存放位置", max_chars=100)
                description = st.text_area("简介", max_chars=500, height=100)

            submitted = st.form_submit_button("添加图书")

            if submitted:
                if not all([isbn, title, author, category]):
                    st.error("请填写带*的必填项")
                else:
                    success, message = self._add_book({
                        'isbn': isbn,
                        'title': title,
                        'author': author,
                        'publisher': publisher,
                        'category': category,
                        'price': price,
                        'total_count': total_count,
                        'source': source,
                        'location': location,
                        'description': description
                    })

                    if success:
                        st.success(message)
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(message)

    def _add_book(self, book_data):
        """添加图书到数据库"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                # 检查ISBN是否已存在
                cursor.execute("SELECT id FROM books WHERE isbn = ?", (book_data['isbn'],))
                existing_book = cursor.fetchone()

                if existing_book:
                    # 更新库存
                    cursor.execute('''
                    UPDATE books 
                    SET total_count = total_count + ?,
                        available_count = available_count + ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    ''', (book_data['total_count'], book_data['total_count'], existing_book['id']))
                    message = f"图书库存已更新，新增{book_data['total_count']}本"
                else:
                    # 设置可用数量
                    book_data['available_count'] = book_data['total_count']

                    # 插入新记录
                    cursor.execute('''
                    INSERT INTO books 
                    (isbn, title, author, publisher, category, price, 
                     total_count, available_count, source, location, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        book_data['isbn'], book_data['title'], book_data['author'],
                        book_data['publisher'], book_data['category'], book_data['price'],
                        book_data['total_count'], book_data['available_count'],
                        book_data['source'], book_data['location'], book_data['description']
                    ))
                    message = "✅ 图书添加成功"

                conn.commit()

                # 记录日志
                user_info = self.auth.get_user_info()
                if user_info:
                    action = 'update_book_stock' if existing_book else 'add_book'
                    self.auth.log_action(
                        user_info['id'],
                        action,
                        'book',
                        f"ISBN: {book_data['isbn']}, 书名: {book_data['title']}"
                    )

                return True, message

            except Exception as e:
                conn.rollback()
                return False, f"❌ 添加失败: {str(e)}"

    def show_batch_import(self):
        """显示批量导入界面"""
        st.title("📥 批量导入图书")

        st.markdown("### 使用说明")
        st.info("""
        1. 下载模板文件，按格式填写图书信息
        2. 上传填写好的Excel文件
        3. 系统将自动导入数据
        
        **支持字段**：ISBN、书名、作者、出版社、分类、单价、数量、来源
        """)

        # 提供模板下载
        if st.button("📋 下载模板"):
            import pandas as pd

            # 创建模板数据
            example_data = {
                'ISBN': ['9787020000001', '9787020000002'],
                '书名': ['示例图书1', '示例图书2'],
                '作者': ['作者1', '作者2'],
                '出版社': ['出版社1', '出版社2'],
                '分类': ['文学', '科技'],
                '单价': [39.90, 68.00],
                '数量': [3, 5],
                '来源': ['购买', '接受捐赠'],
                '存放位置': ['A区1排', 'B区3排'],
                '简介': ['这是一本示例图书', '这是另一本示例图书']
            }

            template_df = pd.DataFrame(example_data)

            # 提供下载
            from utils.excel_handler import export_books_to_excel
            try:
                excel_buffer = export_books_to_excel(template_df, template=True)
                st.download_button(
                    label="⬇️ 下载模板文件",
                    data=excel_buffer,
                    file_name="图书导入模板.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
            except Exception as e:
                st.error(f"生成模板失败: {e}")

        # 文件上传
        uploaded_file = st.file_uploader(
            "选择Excel文件",
            type=['xlsx', 'xls'],
            help="支持.xlsx和.xls格式"
        )

        if uploaded_file:
            # 显示预览
            try:
                import pandas as pd
                df = pd.read_excel(uploaded_file)

                st.subheader("📊 数据预览")
                st.dataframe(df.head(5), use_container_width=True)

                # 导入按钮
                if st.button("开始导入", type="primary"):
                    with st.spinner("正在导入数据..."):
                        result = import_books_from_excel(df)

                        if result['success']:
                            st.success(f"✅ 导入成功！共导入{result['imported']}条记录")

                            if result['updated']:
                                st.info(f"📝 更新{result['updated']}条已存在记录")

                            if result['errors']:
                                st.warning(f"⚠️ 有{len(result['errors'])}条记录导入失败")
                                with st.expander("查看错误详情"):
                                    for error in result['errors']:
                                        st.error(error)

                            # 记录日志
                            user_info = self.auth.get_user_info()
                            if user_info:
                                self.auth.log_action(
                                    user_info['id'],
                                    'batch_import',
                                    'book',
                                    f"导入{result['imported']}条记录，更新{result['updated']}条记录"
                                )

                            time.sleep(2)
                            st.rerun()
                        else:
                            st.error("❌ 导入失败")
                            for error in result['errors']:
                                st.error(error)
            except Exception as e:
                st.error(f"❌ 文件读取失败: {str(e)}")