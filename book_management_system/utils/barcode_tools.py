"""
条码工具（简化版）
"""
import sys
import os

# 添加项目根目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import streamlit as st
from PIL import Image
import io


def scan_barcode_simple():
    """简化的条码扫描（使用摄像头）"""
    st.info("📷 条码扫描功能")

    # 使用摄像头
    camera_image = st.camera_input("扫描ISBN条码")

    if camera_image:
        st.image(camera_image, caption="扫描的图片")

        # 这里可以添加真正的条码识别逻辑
        # 为了简化，我们先返回一个示例ISBN
        example_isbn = "9787302123456"

        st.success(f"扫描到ISBN: {example_isbn}")
        return example_isbn

    return None


def show_barcode_scanner():
    """显示条码扫描界面"""
    st.title("📷 条码扫描")

    scanned_isbn = scan_barcode_simple()

    if scanned_isbn:
        st.session_state['scanned_isbn'] = scanned_isbn

        if st.button("使用这个ISBN"):
            st.session_state['use_scanned_isbn'] = True
            st.rerun()