#!/usr/bin/env python3
"""
测试密码修改功能
"""
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from auth import UserAuth
from database import get_db_connection


def test_password_change():
    """测试密码修改功能"""
    print("🔍 测试密码修改功能...")

    auth = UserAuth()

    # 1. 测试哈希一致性
    print("\n1. 测试哈希一致性:")
    password = "admin123"
    hash1 = auth.hash_password(password)
    print(f"  密码 '{password}' 的哈希: {hash1[:20]}...")

    # 2. 获取测试用户（使用admin）
    print("\n2. 获取测试用户信息:")
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, password_hash FROM users WHERE username = 'admin'")
        admin = cursor.fetchone()

        if admin:
            print(f"  找到用户: {admin['username']} (ID: {admin['id']})")
            print(f"  当前密码哈希: {admin['password_hash'][:20]}...")

            # 3. 测试验证密码
            print("\n3. 测试密码验证:")
            is_correct = auth.verify_password("admin123", admin['password_hash'])
            print(f"  验证 'admin123': {'✅ 正确' if is_correct else '❌ 错误'}")

            # 4. 测试修改密码
            print("\n4. 测试修改密码:")
            try:
                success, message = auth.change_password(
                    admin['id'],
                    "admin123",  # 原密码
                    "newpassword123"  # 新密码
                )
                print(f"  修改密码结果: {'✅ 成功' if success else '❌ 失败'}")
                print(f"  消息: {message}")

                if success:
                    # 验证新密码
                    cursor.execute("SELECT password_hash FROM users WHERE username = 'admin'")
                    new_hash = cursor.fetchone()[0]
                    print(f"  新密码哈希: {new_hash[:20]}...")

                    # 恢复原密码
                    new_hash2 = auth.hash_password("admin123")
                    cursor.execute("UPDATE users SET password_hash = ? WHERE username = 'admin'", (new_hash2,))
                    conn.commit()
                    print("  已恢复原密码")
            except Exception as e:
                print(f"  ❌ 错误: {e}")
                import traceback
                traceback.print_exc()
        else:
            print("  ❌ 未找到admin用户")

    print("\n✅ 测试完成")


if __name__ == "__main__":
    test_password_change()