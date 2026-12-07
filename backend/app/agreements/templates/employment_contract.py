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
)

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
)
