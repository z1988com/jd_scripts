#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cron: 0 0 */6 * * *
new Env('qBittorrent 批量先删后下脚本');
"""

import os
import sys
import time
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

# ================= 读取青龙环境变量 =================
QBIT_HOST = os.environ.get("QBIT_HOST", "127.0.0.1:8080")
QBIT_USERNAME = os.environ.get("QBIT_USERNAME", "admin")
QBIT_PASSWORD = os.environ.get("QBIT_PASSWORD", "adminadmin")
QBIT_SAVE_PATH = os.environ.get("QBIT_SAVE_PATH", "")
QBIT_MAGNETS = os.environ.get("QBIT_MAGNETS", "")

# 删除与添加相关配置
QBIT_DEL_KEYWORD = os.environ.get("QBIT_DEL_KEYWORD", "")  # 要删除的关键词，多个用逗号隔开
QBIT_ADD_COUNT = int(os.environ.get("QBIT_ADD_COUNT", "10"))  # 每次随机添加的最大任务数，默认10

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
        logger.info(f"✅ 成功连接到 qBittorrent: {QBIT_HOST}")
        return client
    except Exception as e:
        error_msg = f"❌ 连接 qBittorrent 失败！\n目标地址: {QBIT_HOST}\n错误详情: {str(e)}"
        logger.error(error_msg)
        if NOTIFY_ENABLED:
            sendNotify("❌ qBittorrent 连接异常", error_msg)
        sys.exit(1)

def delete_torrent_by_keyword(client):
    """步骤一：根据关键字删除任务，并连同物理文件一起彻底删除"""
    if not QBIT_DEL_KEYWORD:
        logger.info("ℹ️ 未配置 QBIT_DEL_KEYWORD，跳过清理操作。")
        return 0

    keywords = [k.strip().lower() for k in QBIT_DEL_KEYWORD.split(',') if k.strip()]
    logger.info(f"🗑️ [步骤 1/3] 开始扫描并清理包含关键字 {keywords} 的任务及物理文件...")
    
    try:
        torrents = client.torrents_info()
    except Exception as e:
        logger.error(f"❌ 获取任务列表失败: {e}")
        return 0

    deleted_count = 0
    for torrent in torrents:
        torrent_name_lower = torrent.name.lower()
        if any(kw in torrent_name_lower for kw in keywords):
            logger.info(f"   -> 发现匹配任务，正在彻底删除: {torrent.name}")
            try:
                # delete_files=True 表示连同硬盘上的物理文件一起删除
                client.torrents_delete(torrent_hashes=torrent.hash, delete_files=True)
                deleted_count += 1
            except Exception as e:
                logger.error(f"   ❌ 删除任务 {torrent.name} 失败: {e}")

    if deleted_count > 0:
        logger.info(f"✅ 成功清理 {deleted_count} 个任务及其物理文件。")
    else:
        logger.info("ℹ️ 未找到需要清理的任务。")
        
    return deleted_count

def add_random_torrents(client):
    """步骤三：从环境变量中随机抽取最多 N 个未下载的磁力链接并提交"""
    logger.info(f"📥 [步骤 3/3] 开始准备批量提交新的下载任务 (目标数量: {QBIT_ADD_COUNT})...")
    
    if not QBIT_MAGNETS:
        logger.warning("⚠️ 未配置 QBIT_MAGNETS 环境变量，跳过添加任务。")
        return

    magnet_list = [m.strip() for m in QBIT_MAGNETS.split(',') if m.strip()]
    if not magnet_list:
        logger.warning("⚠️ 链接列表为空，跳过添加任务。")
        return

    # 获取 qB 中已有的所有 hash，防止 409 Conflict
    existing_hashes = set()
    try:
        for torrent in client.torrents_info():
            existing_hashes.add(torrent.hash.lower())
    except Exception as e:
        logger.error(f"❌ 获取已有任务列表失败: {e}")
        return

    # 过滤出还没下过的链接
    available_magnets = []
    for magnet in magnet_list:
        try:
            hash_part = magnet.split('btih:')[1].split('&')[0].lower()
            if hash_part not in existing_hashes:
                available_magnets.append(magnet)
        except:
            pass

    if not available_magnets:
        logger.info("ℹ️ 列表中的所有链接均已存在于任务列表中，无需重复添加。")
        return

    # 核心逻辑：随机抽取最多 QBIT_ADD_COUNT 个任务
    actual_add_count = min(QBIT_ADD_COUNT, len(available_magnets))
    selected_magnets = random.sample(available_magnets, actual_add_count)
    
    logger.info(f"🎲 成功筛选出 {len(available_magnets)} 个新链接，本次将随机添加 {actual_add_count} 个任务。")

    success_count = 0
    for i, magnet in enumerate(selected_magnets, 1):
        try:
            kwargs = {"urls": magnet, "paused": False}
            if QBIT_SAVE_PATH:
                kwargs["save_path"] = QBIT_SAVE_PATH
                
            client.torrents_add(**kwargs)
            success_count += 1
            logger.info(f"   ✅ [{i}/{actual_add_count}] 任务已提交: {magnet[:50]}...")
            
            # 每次添加后稍微停顿 0.5 秒，防止请求过快导致 qB 处理不过来
            time.sleep(0.5)
            
        except Exception as e:
            if "Conflict" in str(e) or "409" in str(e):
                logger.warning(f"   ⚠️ [{i}/{actual_add_count}] 任务已存在 (Conflict)，跳过。")
            else:
                logger.error(f"   ❌ [{i}/{actual_add_count}] 提交任务失败: {e}")

    if success_count > 0:
        logger.info(f"✅ 批量添加完成，本次共成功提交 {success_count} 个新任务。")
        if NOTIFY_ENABLED:
            sendNotify("🔄 qBittorrent 批量先删后下完成", f"清理完毕，并成功随机提交了 {success_count} 个新任务！")

if __name__ == "__main__":
    logger.info("========== 脚本执行开始 ==========")
    
    # 统一获取一次 client
    client = get_client()
    
    # 1. 先执行清理任务（连同物理文件）
    deleted_count = delete_torrent_by_keyword(client)
    
    # 2. 如果执行了删除操作，强制等待 3 秒，让系统有时间释放磁盘空间
    if deleted_count > 0:
        logger.info("⏳ [步骤 2/3] 等待 3 秒，确保物理文件彻底删除并释放磁盘空间...")
        time.sleep(3)
    else:
        logger.info("⏭️ [步骤 2/3] 无删除操作，无需等待。")
    
    # 3. 执行随机批量添加任务
    add_random_torrents(client)
    
    logger.info("========== 脚本执行结束 ==========")