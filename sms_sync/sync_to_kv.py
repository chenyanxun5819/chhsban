#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地 SMS 同步脚本：从局域网 SMS 系统读取学生数据，推送到 Cloudflare KV
手动运行：python sync_to_kv.py
"""

import requests
import json
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from openpyxl import load_workbook
from dotenv import load_dotenv
import re

requests.packages.urllib3.disable_warnings()

# 加载环境变量
load_dotenv()

SMS_BASE_URL = os.getenv('SMS_BASE_URL', 'http://192.168.0.6')
SMS_USER = os.getenv('SMS_USER')
SMS_PASS = os.getenv('SMS_PASS')
CLOUDFLARE_ACCOUNT_ID = os.getenv('CLOUDFLARE_ACCOUNT_ID')
CLOUDFLARE_NAMESPACE_ID = os.getenv('CLOUDFLARE_NAMESPACE_ID')
CLOUDFLARE_API_TOKEN = os.getenv('CLOUDFLARE_API_TOKEN')

LEAVE_CLASS_PATTERN = re.compile(r'_LEAVE$', re.IGNORECASE)
EXCLUDED_CLASS_PATTERN = re.compile(r'_STAR$', re.IGNORECASE)

# Cloudflare KV API
CF_BASE_URL = f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/storage/kv/namespaces/{CLOUDFLARE_NAMESPACE_ID}"
CF_HEADERS = {
    "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}",
    "Content-Type": "application/json"
}


class SMSSync:
    def __init__(self):
        self.session = None
        self.log = []
        self.students = []
        self.excel_data = {}
        self.term = None

    def log_msg(self, msg: str):
        """记录日志"""
        print(msg)
        self.log.append(msg)

    def login_sms(self) -> bool:
        """登录 SMS 系统"""
        self.log_msg("1️⃣ 登录 SMS 系统...")

        if not SMS_USER or not SMS_PASS:
            self.log_msg("❌ 错误: 缺少 SMS_USER / SMS_PASS，请在 .env 中设置")
            return False

        try:
            self.session = requests.Session()
            self.session.verify = False

            login_url = f"{SMS_BASE_URL}/index.php?r=site/login"
            user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'

            # GET 登录页
            resp = self.session.get(login_url, headers={'User-Agent': user_agent}, timeout=15)
            if resp.status_code != 200:
                self.log_msg(f"❌ 获取登录页失败: HTTP {resp.status_code}")
                return False

            # POST 凭证
            login_data = {
                'LoginForm[username]': SMS_USER,
                'LoginForm[password]': SMS_PASS,
                'login-button': 'login'
            }
            resp = self.session.post(
                login_url,
                data=login_data,
                headers={'User-Agent': user_agent, 'Referer': login_url},
                timeout=15,
                allow_redirects=True
            )

            if 'login' in resp.url.lower():
                self.log_msg("❌ SMS 登录失败：账号或密码错误")
                return False

            self.log_msg("   ✓ SMS 登录成功")
            return True

        except Exception as e:
            self.log_msg(f"❌ 登录异常: {str(e)}")
            return False

    def fetch_all_students(self) -> bool:
        """抓取全校学生名单"""
        self.log_msg("\n2️⃣ 抓取全校学生名单...")

        try:
            # 获取班级列表
            list_url = f"{SMS_BASE_URL}/index.php?r=transaction/studentPerformance/create"
            resp = self.session.get(list_url, timeout=15)

            if resp.status_code != 200:
                self.log_msg(f"❌ 获取班级列表失败: HTTP {resp.status_code}")
                return False

            # 解析班级列表和学期
            self._extract_class_list(resp.text)
            self._extract_term(resp.text)

            if self.term:
                self.log_msg(f"   SMS 目前学期: {self.term['year']} 第{self.term['semester']}学期")

            # 获取第一个班级 ID
            class_select = re.search(r'<select[^>]*name=["\']class_id["\'][^>]*>([\s\S]*?)</select>', resp.text, re.IGNORECASE)
            if not class_select:
                self.log_msg("❌ 未能解析班级选择框")
                return False

            any_class_id = re.search(r'<option[^>]*value=["\']([^"\']*)["\']', class_select.group(1))
            if not any_class_id:
                self.log_msg("❌ 未能获取班级 ID")
                return False

            any_class_id = any_class_id.group(1)

            # 翻页抓取学生
            seen = set()
            page = 1
            max_pages = 10

            while page <= max_pages:
                url = f"{SMS_BASE_URL}/index.php?r=transaction/studentPerformance/create&class_id={any_class_id}&ajax=student-grid&id_page={page}"
                resp = self.session.get(url, timeout=15)

                if resp.status_code != 200:
                    break

                page_students = self._extract_students(resp.text)
                new_count = 0

                for s in page_students:
                    if s['student_id'] not in seen:
                        seen.add(s['student_id'])
                        self.students.append(s)
                        new_count += 1

                self.log_msg(f"   第 {page} 页: {len(page_students)} 条，新增 {new_count} 个")

                if new_count == 0:
                    break

                # 检查是否有下一页
                if f'id_page={page + 1}' not in resp.text:
                    break

                page += 1

            if len(self.students) == 0:
                self.log_msg("❌ 未抓到任何学生数据")
                return False

            self.log_msg(f"   ✓ 共抓到 {len(self.students)} 名学生（已去重）")
            return True

        except Exception as e:
            self.log_msg(f"❌ 抓取异常: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

    def _extract_class_list(self, html: str):
        """解析班级列表"""
        select_match = re.search(r'<select[^>]*name=["\']class_id["\'][^>]*>([\s\S]*?)</select>', html, re.IGNORECASE)
        if not select_match:
            return

        for m in re.finditer(r'<option[^>]*value=["\']([^"\']*)["\'][^>]*>([^<]*)</option>', select_match.group(1)):
            class_id, class_name = m.groups()
            if class_id:
                self.log_msg(f"   找到班级: {class_name}")

    def _extract_term(self, html: str):
        """解析学期信息"""
        m = re.search(r'第\s*(一|二|1|2)\s*学期\s*[,，]\s*(\d{4})', html)
        if m:
            self.term = {
                'year': int(m.group(2)),
                'semester': '一' if m.group(1) in ['一', '1'] else '二'
            }

    def _extract_students(self, html: str) -> List[Dict]:
        """解析学生数据"""
        students = []
        for tag_match in re.finditer(r'<a\b[^>]*data-student_id="[^"]*"[^>]*>', html):
            tag = tag_match.group(0)

            student_id_match = re.search(r'data-student_id="([^"]*)"', tag)
            if not student_id_match:
                continue

            def get_attr(name):
                m = re.search(rf'data-{name}="([^"]*)"', tag)
                return m.group(1) if m else ''

            students.append({
                'student_id': student_id_match.group(1),
                'student_no': get_attr('student_no'),
                'name_en': get_attr('student_name'),
                'name_cn': get_attr('student_cname'),
                'real_class_name': get_attr('class_name'),
            })

        return students

    def load_excel(self) -> bool:
        """读取 Excel 住宿数据"""
        self.log_msg("\n3️⃣ 读取 Excel 住宿数据...")

        try:
            script_dir = Path(__file__).parent
            excel_file = script_dir / "../chhsban-acadoc/chhsban-acadoc/sms_sync/downloader/2026_hostelList.xlsx"

            if not excel_file.exists():
                self.log_msg(f"   ⚠️ 未找到 Excel 文件: {excel_file}，住宿代码将沿用上一版")
                return True

            wb = load_workbook(excel_file)
            ws = wb[wb.sheetnames[0]]

            self.log_msg(f"   使用工作表: {wb.sheetnames[0]}")

            for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                try:
                    student_no = str(row[2]).strip() if row[2] else None
                    gender_boarding = str(row[5]).strip() if row[5] else None

                    if student_no and gender_boarding and student_no != 'None':
                        self.excel_data[student_no] = gender_boarding
                except:
                    continue

            self.log_msg(f"   ✓ 提取完成: {len(self.excel_data)} 条记录")
            return True

        except Exception as e:
            self.log_msg(f"   ⚠️ 读取 Excel 异常: {str(e)}，继续处理")
            return True

    def merge_data(self) -> Dict:
        """合并 SMS 数据和 Excel 数据"""
        self.log_msg("\n4️⃣ 处理学生数据...")

        today = datetime.now().strftime('%Y-%m-%d')
        merged = {}

        for raw in self.students:
            no = str(raw['student_no'])
            sms_class = raw['real_class_name']
            in_leave_class = LEAVE_CLASS_PATTERN.search(sms_class) is not None

            record = {
                'student_id': raw['student_id'],
                'student_no': no,
                'name_en': raw['name_en'],
                'name_cn': raw['name_cn'],
                'sms_class_name': sms_class,
                'sms_status': 'leave_class' if in_leave_class else 'active',
                'real_class_name': sms_class if not in_leave_class else sms_class,
                'joined_at': today,
                'last_seen_at': today,
                'hostel_gender': self.excel_data.get(no) or None,
            }

            merged[no] = record

        self.log_msg(f"   ✓ 合并完成: {len(merged)} 名学生")
        return merged

    def upload_to_kv(self, data: Dict) -> bool:
        """上传到 Cloudflare KV"""
        self.log_msg("\n5️⃣ 上传到 Cloudflare KV...")

        if not all([CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_NAMESPACE_ID, CLOUDFLARE_API_TOKEN]):
            self.log_msg("❌ 错误: 缺少 Cloudflare 凭证，请在 .env 中设置")
            return False

        try:
            # 上传学生数据
            students_data = json.dumps(data, ensure_ascii=False)
            url = f"{CF_BASE_URL}/values/students_by_no"

            resp = requests.put(
                url,
                headers=CF_HEADERS,
                data=students_data.encode('utf-8'),
                timeout=30
            )

            if resp.status_code != 200:
                self.log_msg(f"❌ 上传失败: HTTP {resp.status_code}")
                self.log_msg(f"   响应: {resp.text[:200]}")
                return False

            self.log_msg(f"   ✓ students_by_no 上传成功")

            # 更新 metadata
            active = sum(1 for s in data.values() if s.get('sms_status') == 'active')
            excluded = sum(1 for s in data.values() if EXCLUDED_CLASS_PATTERN.search(s.get('real_class_name', '')))
            left = len(data) - active - excluded

            classes = sorted(set(s['real_class_name'] for s in data.values() if s.get('sms_status') == 'active'))

            metadata = {
                'total_students': active,
                'left_students': left,
                'excluded_students': excluded,
                'total_classes': len(classes),
                'updated_at': datetime.now().isoformat(),
                'sms_term': self.term,
                'synced_from': 'local_script'
            }

            metadata_json = json.dumps(metadata, ensure_ascii=False)
            url = f"{CF_BASE_URL}/values/metadata"

            resp = requests.put(
                url,
                headers=CF_HEADERS,
                data=metadata_json.encode('utf-8'),
                timeout=30
            )

            if resp.status_code != 200:
                self.log_msg(f"⚠️ metadata 上传失败: {resp.status_code}")
            else:
                self.log_msg(f"   ✓ metadata 上传成功")

            # 上传班级列表
            classes_json = json.dumps(classes, ensure_ascii=False)
            url = f"{CF_BASE_URL}/values/classes"

            resp = requests.put(
                url,
                headers=CF_HEADERS,
                data=classes_json.encode('utf-8'),
                timeout=30
            )

            if resp.status_code != 200:
                self.log_msg(f"⚠️ classes 上传失败: {resp.status_code}")
            else:
                self.log_msg(f"   ✓ classes 上传成功")

            self.log_msg(f"\n✅ 在校 {active} 人、离校 {left} 人、不计入 {excluded} 人、{len(classes)} 个班")
            return True

        except Exception as e:
            self.log_msg(f"❌ 上传异常: {str(e)}")
            return False

    def record_sync_status(self, success: bool, error_msg: Optional[str] = None) -> bool:
        """记录同步到 sync_status"""
        self.log_msg("\n📝 记录同步状态...")

        if not all([CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_NAMESPACE_ID, CLOUDFLARE_API_TOKEN]):
            self.log_msg("   ⚠️ 缺少 Cloudflare 凭证，跳过记录")
            return False

        try:
            # 读取现有的 sync_status
            url = f"{CF_BASE_URL}/values/sync_status"
            resp = requests.get(url, headers=CF_HEADERS, timeout=10)

            if resp.status_code == 200:
                status_data = resp.json()
            else:
                status_data = {'runs': []}

            # 创建新的运行记录
            run = {
                'started_at': datetime.now().isoformat(),
                'finished_at': datetime.now().isoformat(),
                'trigger': '桌机更新',
                'triggered_by': 'local_sync_script',
                'result': 'success' if success else 'failed',
                'error': error_msg,
                'total_fetched': len(self.students),
                'active_students': sum(1 for s in self.students if s.get('sms_status') == 'active'),
                'left_students': sum(1 for s in self.students if s.get('sms_status') == 'leave_class'),
                'excluded_students': 0,  # 由 KV 中的数据决定
                'synced_from': 'local_script'
            }

            # 保留最近 20 条记录
            runs = status_data.get('runs', [])
            runs = [run] + runs[:19]

            status_data['last_run'] = run
            status_data['last_success_at'] = run['finished_at'] if success else status_data.get('last_success_at')
            status_data['runs'] = runs

            # 上传到 KV
            status_json = json.dumps(status_data, ensure_ascii=False)
            url = f"{CF_BASE_URL}/values/sync_status"

            resp = requests.put(
                url,
                headers=CF_HEADERS,
                data=status_json.encode('utf-8'),
                timeout=30
            )

            if resp.status_code == 200:
                self.log_msg(f"   ✓ sync_status 记录成功")
                return True
            else:
                self.log_msg(f"   ⚠️ sync_status 记录失败: HTTP {resp.status_code}")
                return False

        except Exception as e:
            self.log_msg(f"   ⚠️ 记录异常: {str(e)}")
            return False

    def run(self) -> bool:
        """运行完整的同步流程"""
        self.log_msg("=" * 60)
        self.log_msg("🚀 本地 SMS → Cloudflare KV 同步")
        self.log_msg("=" * 60 + "\n")

        try:
            if not self.login_sms():
                self.record_sync_status(False, "SMS 登录失败")
                return False

            if not self.fetch_all_students():
                self.record_sync_status(False, "抓取学生名单失败")
                return False

            if not self.load_excel():
                self.record_sync_status(False, "读取 Excel 失败")
                return False

            merged = self.merge_data()

            if not self.upload_to_kv(merged):
                self.record_sync_status(False, "上传到 KV 失败")
                return False

            self.log_msg("\n" + "=" * 60)
            self.log_msg("✅ 同步完成！")
            self.log_msg("=" * 60)

            # 记录成功的同步
            self.record_sync_status(True)
            return True

        except Exception as e:
            self.log_msg(f"\n❌ 错误: {str(e)}")
            self.record_sync_status(False, str(e))
            import traceback
            traceback.print_exc()
            return False


if __name__ == "__main__":
    import sys

    sync = SMSSync()
    success = sync.run()

    sys.exit(0 if success else 1)
