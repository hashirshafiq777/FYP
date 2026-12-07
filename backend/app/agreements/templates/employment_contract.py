"""Employment contract between an employer and one employee."""

from __future__ import annotations

from app.agreements.templates.base import (
    ENTIRE_AGREEMENT,
    GOVERNING_LAW,
    SPECIAL_TERMS,
    Clause,
    Field,
    Section,
    Template,
    agreement_fields,
    party_description,
    party_fields,
    special_terms_field,
    witness_fields,
)
from app.agreements.risk_rules import Rule, number
from app.agreements.templates.base import WITNESS_SECTION
from app.agreements.templates.common_rules import witnesses_missing

EMPLOYMENT_CONTRACT = Template(
    id="employment_contract",
    title="Employment Contract",
    title_ur="ملازمت کا معاہدہ",
    description="For hiring an employee: job, salary, hours, leave and notice.",
    description_ur="ملازم رکھنے کے لیے: کام، تنخواہ، اوقات، چھٹیاں اور نوٹس۔",
    party_1="Employer",
    party_1_ur="آجر",
    party_2="Employee",
    party_2_ur="ملازم",
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Employer", "آجر"),
        Section("party_2", "Employee", "ملازم"),
        Section("job", "The job", "ملازمت"),
        Section("money", "Salary and leave", "تنخواہ اور چھٹیاں"),
        Section("terms", "Other terms", "دیگر شرائط"),
        WITNESS_SECTION,
    ),
    fields=(
        *agreement_fields(),
        *party_fields(
            "party_1",
            "party_1",
            name_label="Employer's name (person or company)",
            name_label_ur="آجر کا نام (فرد یا کمپنی)",
            person=False,
        ),
        *party_fields("party_2", "party_2", name_label="Employee's full name", name_label_ur="ملازم کا پورا نام"),
        Field("job_title", "Job title", "عہدہ", "job"),
        Field("work_location", "Place of work", "کام کی جگہ", "job"),
        Field(
            "working_hours",
            "Working hours",
            "اوقات کار",
            "job",
            hint="For example: 9:00 am to 6:00 pm, Monday to Friday",
            hint_ur="مثلاً: صبح 9 سے شام 6 بجے، پیر سے جمعہ",
        ),
        Field("duties", "Main duties", "اہم ذمہ داریاں", "job", kind="textarea", required=False),
        Field("start_date", "First day of work", "ملازمت کا پہلا دن", "job", kind="date"),
        Field("probation_months", "Probation period (months)", "آزمائشی مدت (ماہ)", "job", kind="number", required=False),
        Field("monthly_salary", "Monthly salary (Rs.)", "ماہانہ تنخواہ (روپے)", "money", kind="money"),
        Field(
            "salary_pay_day",
            "Salary is paid by this day of each month",
            "ہر ماہ تنخواہ اس تاریخ تک دی جائے گی",
            "money",
            kind="number",
            hint="A day from 1 to 28, for example 5",
            hint_ur="1 سے 28 تک کوئی تاریخ، مثلاً 5",
        ),
        Field("annual_leave_days", "Paid leave per year (days)", "سالانہ تنخواہ کے ساتھ چھٹیاں (دن)", "money", kind="number"),
        Field("benefits", "Other benefits", "دیگر مراعات", "money", kind="textarea", required=False),
        Field("notice_period_days", "Notice to end employment (days)", "ملازمت ختم کرنے کا نوٹس (دن)", "terms", kind="number"),
        special_terms_field("terms"),
        *witness_fields(),
    ),
    preamble=(
        "This Employment Contract is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1", person=False)
        + ' (the "Employer"), and '
        + party_description("party_2")
        + ' (the "Employee").'
    ),
    clauses=(
        Clause(
            "Position",
            "The Employer employs the Employee as {job_title}, starting on {start_date}. The "
            "Employee shall work at {work_location}.",
        ),
        Clause("Duties", "The Employee's main duties are: {duties}.", requires=("duties",)),
        Clause(
            "Probation",
            "The first {probation_months} months are a probation period. During probation either "
            "party may end the employment by giving 7 days' written notice.",
            requires=("probation_months",),
        ),
        Clause(
            "Working hours",
            "The Employee's normal working hours are {working_hours}. Work beyond normal hours "
            "shall be paid or compensated as required by the applicable labour law.",
        ),
        Clause(
            "Salary",
            "The Employer shall pay the Employee a salary of {monthly_salary} per month, on or "
            "before day {salary_pay_day} of the following month, after any deduction required by law. "
            "The Employer shall give the Employee a salary slip for every payment.",
        ),
        Clause("Other benefits", "The Employee is also entitled to: {benefits}.", requires=("benefits",)),
        Clause(
            "Leave",
            "The Employee is entitled to {annual_leave_days} days of paid leave in each year of "
            "service, in addition to public holidays and any other leave required by law.",
        ),
        Clause(
            "Confidentiality",
            "The Employee shall not disclose the Employer's confidential business information to "
            "anyone outside the business, during or after the employment, except as required by law.",
        ),
        Clause(
            "Ending the employment",
            "After probation, either party may end the employment by giving {notice_period_days} "
            "days' written notice, or salary in place of notice. The Employer may end the employment "
            "without notice only for serious misconduct, after giving the Employee a fair chance to "
            "explain.",
        ),
        Clause(
            "Final settlement",
            "When the employment ends, the Employer shall pay all salary and other dues earned up "
            "to the last working day within 30 days, and the Employee shall return the Employer's "
            "property.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
    party_1_terms=(
        'Employ the Employee as {job_title} from {start_date}.',
        'Pay a salary of {monthly_salary} per month by day {salary_pay_day} of the following month, with a salary slip.',
        'Give {annual_leave_days} days of paid leave each year, in addition to public holidays.',
        "Give {notice_period_days} days' written notice, or salary in place of notice, before ending the employment.",
    ),
    party_2_terms=(
        'Work as {job_title} at {work_location} during the hours {working_hours}.',
        "Keep the Employer's confidential information private, during and after the employment.",
        "Give {notice_period_days} days' written notice before leaving, and return the Employer's property.",
    ),
    rules=(
        Rule(
            id='probation_over_three_months',
            severity='medium',
            protects='party_2',
            when=lambda v: (number(v, "probation_months") or 0) > 3,
            title='The probation period is longer than three months',
            title_ur='آزمائشی مدت تین ماہ سے زیادہ ہے',
            detail='During probation the Employee can be dismissed on very short notice. A long probation keeps the Employee insecure for longer.',
            detail_ur='آزمائشی مدت میں ملازم کو بہت کم نوٹس پر نکالا جا سکتا ہے۔ لمبی آزمائشی مدت ملازم کو زیادہ دیر غیر محفوظ رکھتی ہے۔',
            advice='Agree a probation of three months or less.',
            advice_ur='تین ماہ یا اس سے کم آزمائشی مدت طے کریں۔',
            basis='Industrial and Commercial Employment (Standing Orders) Ordinance 1968, Standing Order 1: a probationer is employed on trial for three months. It applies to the establishments that Ordinance covers.',
            basis_ur='انڈسٹریل اینڈ کمرشل ایمپلائمنٹ (اسٹینڈنگ آرڈرز) آرڈیننس 1968، اسٹینڈنگ آرڈر 1: آزمائشی ملازم تین ماہ کے لیے رکھا جاتا ہے۔ یہ ان اداروں پر لاگو ہے جو اس آرڈیننس کے دائرے میں آتے ہیں۔',
            question='Pakistan mein probation period ziyada se ziyada kitna ho sakta hai?',
            fields=('probation_months',),
            acceptance='The Employee confirms that he knows the probation period is longer than three months, and that he has agreed to it of his own free will.',
        ),
        Rule(
            id='notice_under_one_month',
            severity='medium',
            protects='party_2',
            when=lambda v: number(v, "notice_period_days") is not None and number(v, "notice_period_days") < 30,
            title='The notice period is shorter than one month',
            title_ur='نوٹس کی مدت ایک ماہ سے کم ہے',
            detail="The Employee could lose the job with less than a month's warning or pay.",
            detail_ur='ملازم ایک ماہ سے کم مہلت یا تنخواہ پر ملازمت سے محروم ہو سکتا ہے۔',
            advice="Agree at least 30 days' notice or salary in place of notice.",
            advice_ur='کم از کم 30 دن کا نوٹس یا اس کے بدلے تنخواہ طے کریں۔',
            basis="Industrial and Commercial Employment (Standing Orders) Ordinance 1968, Standing Order 12: one month's notice, or wages in place of notice, to end a permanent worker's employment. It applies to the establishments that Ordinance covers.",
            basis_ur='اسٹینڈنگ آرڈرز آرڈیننس 1968، اسٹینڈنگ آرڈر 12: مستقل ملازم کی ملازمت ختم کرنے کے لیے ایک ماہ کا نوٹس یا اس کے بدلے تنخواہ۔ یہ ان اداروں پر لاگو ہے جو اس آرڈیننس کے دائرے میں آتے ہیں۔',
            question='Naukri se nikalne ke liye kitne din ka notice dena zaroori hai?',
            fields=('notice_period_days',),
            acceptance='The Employee confirms that he knows the notice period is shorter than one month, and that he has agreed to it of his own free will.',
        ),
        Rule(
            id='leave_under_fourteen_days',
            severity='medium',
            protects='party_2',
            when=lambda v: number(v, "annual_leave_days") is not None and number(v, "annual_leave_days") < 14,
            title='Paid annual leave is less than 14 days',
            title_ur='سالانہ تنخواہ والی چھٹیاں 14 دن سے کم ہیں',
            detail='The Employee gets less paid annual leave than the usual legal minimum.',
            detail_ur='ملازم کو عام قانونی کم از کم حد سے کم سالانہ چھٹیاں مل رہی ہیں۔',
            advice='Agree at least 14 days of paid annual leave.',
            advice_ur='کم از کم 14 دن کی سالانہ تنخواہ والی چھٹیاں طے کریں۔',
            basis='Factories Act 1934, section 49-B: fourteen days of annual holidays with pay after twelve months of service. It applies to the workplaces that Act covers.',
            basis_ur='فیکٹریز ایکٹ 1934، دفعہ 49-B: بارہ ماہ کی ملازمت کے بعد چودہ دن کی سالانہ تنخواہ والی چھٹیاں۔ یہ ان جگہوں پر لاگو ہے جو اس ایکٹ کے دائرے میں آتی ہیں۔',
            question='Ek saal mein kitni paid chhuttiyan milna qanooni haq hai?',
            fields=('annual_leave_days',),
            acceptance='The Employee confirms that he knows the paid annual leave is less than 14 days, and that he has agreed to it of his own free will.',
        ),
        Rule(
            id='salary_paid_late',
            severity='low',
            protects='party_2',
            when=lambda v: (number(v, "salary_pay_day") or 0) > 10,
            title='Salary is paid after the 10th of the following month',
            title_ur='تنخواہ اگلے مہینے کی 10 تاریخ کے بعد دی جائے گی',
            detail='Wages are normally due within the first week to ten days after the month ends.',
            detail_ur='اجرت عام طور پر مہینہ ختم ہونے کے بعد پہلے ہفتے سے دس دن کے اندر واجب الادا ہوتی ہے۔',
            advice='Agree a pay day on or before the 7th.',
            advice_ur='7 تاریخ یا اس سے پہلے کی تاریخ طے کریں۔',
            basis='Payment of Wages Act 1936, section 5: wages are to be paid before the expiry of the seventh day (the tenth in larger establishments) after the wage period. It applies to the workplaces that Act covers.',
            basis_ur='پیمنٹ آف ویجز ایکٹ 1936، دفعہ 5: اجرت مدت ختم ہونے کے بعد ساتویں دن (بڑے اداروں میں دسویں دن) سے پہلے ادا کی جائے۔ یہ ان جگہوں پر لاگو ہے جو اس ایکٹ کے دائرے میں آتی ہیں۔',
            question='Tankhwah mahine ki kis tareekh tak milna zaroori hai?',
            fields=('salary_pay_day',),
        ),
        witnesses_missing(),
    ),
)
