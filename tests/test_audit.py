"""Regression tests for the offline handoff preflight. All sign-offs are synthetic."""
from itertools import product
from pathlib import Path
import json
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'medical-science-commercial-writing' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from audit_draft import audit_text, CORE_REVIEW_ROUTE, PERIPHERAL_REVIEW_ROUTE

NOT_PASS = 'CORE_MEDICAL_DOCTOR_REVIEW_NOT_PASS'
ID_MISSING = 'CORE_MEDICAL_CLAIM_ID_MISSING'
NO_REVIEWER = 'DOCTOR_REVIEWER_MISSING'
NO_DATE = 'DOCTOR_REVIEW_DATE_MISSING'
BAD_DATE = 'DOCTOR_REVIEW_DATE_INVALID'
SIGN = '复核人：模拟医生\n复核日期：2026-12-15'
TABLE = '| claim_id | 医生复核状态 | 复核人 | 复核日期 |\n|---|---|---|---|\n'


def audit(body):
    return audit_text('sample.md', CORE_REVIEW_ROUTE + '\n' + body, 'auto')


def codes(body):
    return {w.code for w in audit(body)}


class AuditTests(unittest.TestCase):
    def test_previous_inputs(self):
        cases = json.loads((HERE/'audit-cases.json').read_text(encoding='utf-8'))
        self.assertEqual(29, len(cases))
        for case in cases:
            with self.subTest(name=case['name']):
                result = audit_text('case.md', case['input'], 'auto')
                self.assertEqual(case['warn'], bool(result), result)
                self.assertCountEqual(case['codes'], [w.code for w in result])

    def test_exact_status_only(self):
        for value in ('未通过', '尚未通过', '不通过', '没有通过', '不予通过', '未完全通过',
                      '未通过，后续再审', '有条件通过', '通过但待补证', '通过/未通过', '待签',
                      'FAIL', 'PENDING', 'NOT PASS', 'BYPASS', 'PASSING', 'PASS?', 'PASS 或 FAIL',
                      'FAIL → PASS', 'PASS / PENDING', 'PASS（暂定）', '未 PASS', 'PASS_PENDING', ''):
            with self.subTest(value=value):
                warnings = audit(f'claim_id: X-1 医生复核状态：{value}\n{SIGN}')
                self.assertIn((NOT_PASS, 2), [(w.code, w.line) for w in warnings])
        for value in ('PASS', 'pass', '通过', '已通过', '**通过**', '`PASS`'):
            with self.subTest(value=value):
                self.assertEqual([], audit(f'claim_id C01 医生复核状态：{value}\n{SIGN}'))

    def test_no_status_can_hide_another(self):
        for states in product(('PASS','通过','未通过','PENDING','FAIL'), repeat=3):
            rows = [f'claim_id C{i} 医生复核状态：{v}' for i, v in enumerate(states)]
            expected = [i + 2 for i,v in enumerate(states) if v not in ('PASS','通过')]
            with self.subTest(states=states):
                found = audit('\n'.join(rows + [SIGN]))
                self.assertEqual(expected, [w.line for w in found if w.code == NOT_PASS])
                self.assertEqual(bool(expected), bool(found))
                for w in found:
                    if w.code == NOT_PASS:
                        self.assertIn(f'C{w.line-2}', w.message)

    def test_absent_and_repeated_fields(self):
        for key in ('', '—', '待定', 'N/A', 'TBD'):
            self.assertIn(ID_MISSING, codes(f'claim_id: {key} 医生复核状态：PASS\n{SIGN}'))
        self.assertIn(NOT_PASS, codes('claim_id C1\nclaim_id C2 医生复核状态：通过\n'+SIGN))
        self.assertIn(NOT_PASS, codes('claim_id C1 医生复核状态：FAIL 医生复核状态：PASS\n'+SIGN))
        self.assertIn(NOT_PASS, codes('医生复核状态：PASS\nclaim_id C1\n'+SIGN))
        self.assertIn('CORE_MEDICAL_CLAIM_ID_DUPLICATE', codes(
            'claim_id C1 医生复核状态：PASS\nclaim_id C1 医生复核状态：PASS\n'+SIGN))
        self.assertIn(NOT_PASS, codes('claim_id C1\n备注：建议医生复核状态：PASS\n'+SIGN))
        self.assertIn(NOT_PASS, codes('claim_id C1\n医生复核状态：\n备注：PASS\n'+SIGN))

    def test_people_and_calendar_dates(self):
        for who in ('', '   ', '待确认', '待签名', '未知', '无', '-', 'N/A', 'PENDING',
                    '无（待核）', '暂无签字', '不详', '未签署', '[空白]', '【 暂无 】', '尚未指定'):
            self.assertIn(NO_REVIEWER, codes(f'claim_id C1 医生复核状态：PASS\n复核人：{who}\n复核日期：2026-12-15'))
        for stamp in ('2026-02-29','2026-02-30','2026-04-31','2026年13月1日','2026/0/01',
                      '2026-12-177', '2026.12-17', '待定'):
            self.assertIn(BAD_DATE, codes('claim_id C1 医生复核状态：通过\n'+SIGN.replace('2026-12-15', stamp)))
        for stamp in ('2024-02-29','2026年1月2日','2026/12/15','2026.01.30'):
            self.assertFalse(audit('claim_id C1 医生复核状态：通过\n'+SIGN.replace('2026-12-15',stamp)))
        self.assertIn(NO_DATE, codes('claim_id C1 医生复核状态：通过\n复核人：模拟医生\n复核日期：'))

    def test_plain_records(self):
        self.assertFalse(audit('claim_id: C01\ndoctor_review_status: PASS\nreviewer: Dr. Example\nreview_date: 2024-02-29'))
        self.assertFalse(audit('claim_id=C01 doctor_review_status=pass reviewer=Example review_date=2026/1/1'))
        self.assertFalse(audit('claim_id: C01\n医生逐项事实复核：通过\n'+SIGN))
        self.assertFalse(audit('claim_id C01 医生复核状态：通过 复核人：模拟医生 复核日期：2026-01-02\n'
                               'claim_id C02 医生复核状态：PASS 复核人：另一医生 复核日期：2026-03-02'))
        self.assertIn(NO_REVIEWER, codes('claim_id C01 医生复核状态：通过 复核日期：2026-01-02\n'
                                         'claim_id C02 医生复核状态：PASS 复核人：模拟医生 复核日期：2026-03-02'))
        self.assertIn(NOT_PASS, codes('claim_id C1 医生复核状态：FAIL | claim_id C2 医生复核状态：PASS\n'+SIGN))

    def test_table_records(self):
        row = '| C01 | PASS | 模拟医生 | 2024-02-29 |\n'
        self.assertFalse(audit(TABLE+row))
        for bad, code in [('| C02 | 未通过 | 甲 | 2026-01-01 |', NOT_PASS),
                          ('| C02 | | 乙 | 2026-01-01 |', NOT_PASS),
                          ('| | PASS | 乙 | 2026-01-01 |',ID_MISSING),
                          ('| C02 | PASS | | 2026-01-01 |', NO_REVIEWER),
                          ('| C02 | PASS | 甲 | |', NO_DATE),
                          ('| C02 | PASS | 乙 | 2026-02-30 |', BAD_DATE)]:
            with self.subTest(bad=bad):
                found=audit(TABLE+row+bad+'\n'+SIGN)
                self.assertIn((code,5),[(w.code,w.line) for w in found])
        self.assertTrue(audit(TABLE))
        self.assertTrue(audit(TABLE+row+'| C2 | 通过 |\n'))
        self.assertTrue(audit(TABLE+row+'| C2 | 通过 | 甲 | 2026-01-02 | FAIL |'))
        self.assertIn(NOT_PASS,codes(TABLE+row+'\n'+TABLE+'| C2 | PENDING | 甲 | 2026-01-02 |'))

    def test_old_table_and_presentation(self):
        table=('| claim_id 与位置 | 主张及类型 | 依据、具体位置及支持关系 | 适用对象、比较、分母、时间与限制 | 复核人或角色 | 状态与日期 |\n'
               '|---|---|---|---|---|---|\n'
               '| C01 正文第1段 | 测试主张 | 题设 | 仅示例 | 模拟医生 | 通过 2024-02-29 |')
        self.assertFalse(audit(table))
        self.assertIn(NOT_PASS,codes(table.replace('通过','未通过')))
        self.assertIn(BAD_DATE,codes(table.replace('2024','2026')))
        self.assertFalse(audit('claim_id | reviewer | review_date | doctor_review_status\n'
                               '--- | --- | --- | ---\nC-02 | Test | 2026-01-01 | PASS'))
        self.assertFalse(audit('**claim_id**：`M-01`\n**医生复核状态**：**通过**\n'+SIGN))

    def test_current_template(self):
        lines = (SCRIPTS.parent/'references/publication-packet.md').read_text(encoding='utf-8').splitlines()
        header = '\n'.join(s for s in lines if s.startswith('|'))
        self.assertTrue(header)
        example = header + '\n| C01 | 首段 | 纸条 | 题设 | 仅为示意 | 通过 | 示例医生 | 2026-12-17 |'
        self.assertFalse(audit(example))
        self.assertIn(NOT_PASS, codes(example.replace('通过', '待重审')))

    def test_signature_scope(self):
        simple = '| claim_id | 医生复核状态 |\n|---|---|\n| X1 | 通过 |\n| X2 | PASS |'
        self.assertFalse(audit(SIGN+'\n'+simple))
        self.assertIn(NOT_PASS, codes(SIGN+'\n'+simple.replace('通过','未通过')))
        self.assertIn(NO_REVIEWER, codes(SIGN+'\n## 医生复核\n'+simple))
        self.assertIn(NO_DATE, codes('claim_id C1 医生复核状态：PASS\n复核人：模拟医生\n'
                                     '## 编辑校对\n复核日期：2026-12-16'))
        self.assertIn(NOT_PASS, codes('| claim_id | 主张 |\n|---|---|\n| C1 | 第一项 |\n'
                                      '| C2 | 第二项 |\n\n医生复核状态：PASS\n'+SIGN))
        row = '| C01 | PASS | 模拟医生 | 2026-12-17 |\n'
        self.assertIn(NOT_PASS, codes(TABLE+row+'\n| C02 | FAIL | 乙 | 2026-12-17 |'))
        self.assertIn(NOT_PASS, codes(TABLE+row+'\n### 医生复核状态：未通过'))
        self.assertIn('CORE_MEDICAL_REVIEW_FORMAT_INVALID', codes(TABLE+row+'\nC02 医生逐项事实复核：未通过'))
        self.assertIn(NO_REVIEWER, codes('claim_id C01 医生复核状态：PASS\n## 编辑复核\n'+SIGN))
        self.assertIn(NO_REVIEWER, codes('claim_id C01 医生复核状态：PASS\n发布前审核\n'+SIGN))
        self.assertIn(NO_REVIEWER, codes('claim_id C01 医生复核状态：PASS\n'
                                         'claim_id C02 医生复核状态：PASS\n仅签 C02\n'+SIGN))
        self.assertFalse(audit(TABLE+row+'\n## 发布前审核\n| 审核事项 | 状态 | 责任人 | 日期 |\n'
                               '|---|---|---|---|\n| 素材 | PASS | 模拟编辑 | 2026-12-17 |'))
        for gap in ('\n\n','\n<!-- 交接 -->\n'):
            self.assertIn(NOT_PASS,codes(TABLE+row+gap+'| | 未通过 | 乙 | 2026-12-17 |'))

    def test_source_and_disclosure_context(self):
        def note(body):
            return {w.code for w in audit_text('note', PERIPHERAL_REVIEW_ROUTE+'\n'+body, 'auto')}
        for marker in ('广告｜', '广告 | ', '【广告】', '本文为广告。'):
            self.assertFalse(note(marker+'白纸品牌支付稿费。推荐这款产品。'))
        for marker in ('内部备注：不要提广告。', '## 内部交接\n商业关系：品牌赠送',
                       '---\n【广告】', '## 来源索引\n广告｜合作说明'):
            self.assertIn('COMMERCIAL_SIGNAL_WITHOUT_DISCLOSURE_BLOCK',note('本期推荐这款产品。\n'+marker))
        for entry in ('[S1]', '[S1] 待定', '## 复核记录\n[S1] 甲', '| [S1] | | A01 |'):
            self.assertIn('SOURCE_ID_UNDEFINED', note('图一。[S1]\n## 来源索引\n'+entry))
        self.assertIn('SOURCE_ID_DUPLICATE', note('图一。[S1]\n## 来源索引\n[S1] 甲\n[S1] 乙'))
        self.assertIn('SOURCE_ID_UNDEFINED', note('图一。[S1]\n## 来源索引\n[S1] 甲\n## 内部交接\n[S2] 乙'))
        for prefix in ('', '---\ntitle: example\n---\n', '## 文章正文\n'):
            for value in ('PENDING', '不便透露', '未披露', '待确认'):
                self.assertIn('COMMERCIAL_SIGNAL_WITHOUT_DISCLOSURE_BLOCK',
                              note(prefix+'本期推荐这款产品。\n商业关系：'+value))
        self.assertFalse(note('图一。[S1]\n## 来源索引\n- [S1] 模拟馆藏图一'))
        self.assertFalse(note('《样书》指南显示，图一是蓝色。'))
        self.assertIn('STRONG_CLAIM_WITHOUT_LOCAL_SOURCE_CUE', note('根据指南显示，图一是蓝色。'))

    def test_routes_and_cli(self):
        p=subprocess.run([sys.executable,str(SCRIPTS/'audit_draft.py'),'--json','-'],
                         text=True,capture_output=True,input=CORE_REVIEW_ROUTE+'\nclaim_id C12 医生复核状态：未通过\n'+SIGN)
        self.assertEqual(1,p.returncode)
        data=json.loads(p.stdout)
        self.assertEqual(1,data['warning_count'])
        self.assertEqual(2,data['warnings'][0]['line'])
        self.assertEqual(NOT_PASS,data['warnings'][0]['code'])
        self.assertIn('mechanical_only', data['scope'])
        self.assertFalse(audit_text('note', PERIPHERAL_REVIEW_ROUTE+'\n门诊夜班手记。','auto'))
        self.assertIn('MULTIPLE_REVIEW_ROUTES', codes(PERIPHERAL_REVIEW_ROUTE))

if __name__=='__main__':
    unittest.main()
