#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cron: 0 0 */6 * * *
new Env('qBittorrent 随机控制脚本'); 
"""

import os
import sys
import random
import logging

try:
    import qbittorrentapi
except ImportError:
    print("⚠️ 未检测到 qbittorrent-api，正在尝试自动安装...")
    os.system("pip3 install qbittorrent-api")
    import qbittorrentapi

# ================= 引入青龙通知模块 =================
try:
    from notify import sendNotify
    NOTIFY_ENABLED = True
except ImportError:
    NOTIFY_ENABLED = False
    print("⚠️ 未找到青龙 notify.py，通知功能将不可用。")

# ================= 读取青龙环境变量 =================
QBIT_HOST = os.environ.get("QBIT_HOST", "127.0.0.1:8080")
QBIT_USERNAME = os.environ.get("QBIT_USERNAME", "admin")
QBIT_PASSWORD = os.environ.get("QBIT_PASSWORD", "adminadmin")
QBIT_SAVE_PATH = os.environ.get("QBIT_SAVE_PATH", "")
QBIT_MAGNETS = os.environ.get("QBIT_MAGNETS", "")
QBIT_DEL_KEYWORD = os.environ.get("QBIT_DEL_KEYWORD", "")

# 配置日志输出格式
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def get_client():
    """初始化并返回 qBittorrent 客户端"""
    try:
        client = qbittorrentapi.Client(
            host=QBIT_HOST, 
            username=QBIT_USERNAME, 
            password=QBIT_PASSWORD
        )
        client.auth_log_in()
        logger.info("✅ 成功连接到 qBittorrent")
        return client
    except Exception as e:
        logger.error(f"❌ 连接 qBittorrent 失败: {e}")
        # 发送失败通知
        if NOTIFY_ENABLED:
            sendNotify("❌ qBittorrent 连接失败", f"无法连接到 qBittorrent，请检查配置。\n错误信息：{e}")
        sys.exit(1)

def add_random_torrent():
    """从环境变量中随机抽取一个磁力链接并提交下载"""
    if not QBIT_MAGNETS:
        logger.warning("⚠️ 未配置 QBIT_MAGNETS 环境变量，跳过添加任务。")
        return

    magnet_list = [m.strip() for m in QBIT_MAGNETS.split(',') if m.strip()]
    if not magnet_list:
        logger.warning("⚠️ 链接列表为空，跳过添加任务。")
        return

    random_magnet = random.choice(magnet_list)
    logger.info(f"🎲 随机选中链接: {random_magnet[:60]}...")

    client = get_client()
    try:
        kwargs = {"urls": random_magnet, "paused": False}
        if QBIT_SAVE_PATH:
            kwargs["save_path"] = QBIT_SAVE_PATH
            
        client.torrents_add(**kwargs)
        logger.info("✅ 任务已成功提交至 qBittorrent")
        
        # 发送添加成功通知
        if NOTIFY_ENABLED:
            sendNotify("📥 qBittorrent 任务添加成功", f"已随机提交新任务：\n{random_magnet[:100]}...")
            
    except Exception as e:
        logger.error(f"❌ 提交任务失败: {e}")
        if NOTIFY_ENABLED:
            sendNotify("❌ qBittorrent 任务添加失败", f"提交任务时发生错误：\n{e}")

def delete_torrent_by_keyword():
    """根据关键字删除任务"""
    if not QBIT_DEL_KEYWORD:
        logger.info("ℹ️ 未配置 QBIT_DEL_KEYWORD，跳过删除操作。")
        return

    client = get_client()
    torrents = client.torrents_info()
    deleted_count = 0

    logger.info(f"🔍 开始扫描包含关键字 [{QBIT_DEL_KEYWORD}] 的任务...")
    for torrent in torrents:
        if QBIT_DEL_KEYWORD.lower() in torrent.name.lower():
            logger.info(f"🗑️ 发现匹配任务: {torrent.name}")
            client.torrents_delete(torrent_hashes=torrent.hash, delete_files=False)
            deleted_count += 1

    if deleted_count > 0:
        logger.info(f"✅ 成功清理 {deleted_count} 个任务。")
        # 发送删除成功通知
        if NOTIFY_ENABLED:
            sendNotify("🗑️ qBittorrent 任务清理完成", f"已根据关键字 [{QBIT_DEL_KEYWORD}] 清理了 {deleted_count} 个任务。")
    else:
        logger.info("ℹ️ 未找到匹配的任务。")

if __name__ == "__main__":
    logger.info("========== 脚本执行开始 ==========")
    
    # 1. 执行随机添加任务
    add_random_torrent()
    
    # 2. 执行关键字删除任务 (如需开启请取消注释)
    # delete_torrent_by_keyword() 
    
    logger.info("========== 脚本执行结束 ==========")