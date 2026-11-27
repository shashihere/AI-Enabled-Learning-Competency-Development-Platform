"""Seed realistic data for India's Official Statistical System (OSS) platform."""
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.accounts.models import EmployeeProfile, User
from apps.analytics.models import CompetencyProgress, LearningActivity
from apps.assessments.models import (
    Assessment,
    AssessmentQuestion,
    Question,
    QuestionBank,
    QuestionOption,
)
from apps.competencies.models import (
    Competency,
    CompetencyCategory,
    EmployeeCompetency,
    RoleCompetency,
)
from apps.documents.models import LearningDocument
from apps.documents.views import process_learning_document
from apps.learning.models import Course, CourseCompetency, CourseEnrollment, IGOTCourse
from apps.notifications.models import Notification
from apps.organization.models import Department, Designation


SAMPLE_DOCUMENT_TEXT = """National Statistical Training Academy — Module 1: Statistical Sampling & Survey Methodology

Page 1: Foundations of Probability Sampling in Official Statistics
Official statistical surveys conducted across India rely on scientifically designed probability sampling frames to generate unbiased national and sub-national estimates. In simple random sampling (SRS), every unit in the sampling frame has an equal, non-zero probability of selection. However, when a population exhibits distinct regional, urban-rural, or socioeconomic heterogeneity, stratified random sampling divides the population into homogeneous subgroups called strata before selecting independent samples from each stratum. Stratification improves estimator precision and ensures adequate representation of smaller domains.

Page 2: Multi-Stage Sampling, Cluster Sampling, and Frame Coverage
Large-scale household surveys such as socio-economic and labour force surveys commonly employ multi-stage stratified sampling designs. First-stage units (FSUs), such as census enumeration blocks in urban areas or villages in rural areas, are selected with probability proportional to size (PPS). Unlike stratified sampling where units within strata are homogeneous, cluster sampling groups heterogeneous units into clusters and selects whole clusters randomly to minimize field travel costs. Maintaining an updated sampling frame prevents under-coverage bias and duplicate enumeration.

Page 3: Data Quality, Imputation, and Survey Estimation
Non-response and item missingness can distort official indicators such as the Consumer Price Index (CPI) and Index of Industrial Production (IIP). Statistical officers apply design weights adjusted for non-response and post-stratification calibration. Hot-deck imputation replaces missing item values with observed values from a respondent sharing similar auxiliary characteristics. Variance estimation in complex multi-stage surveys uses methods such as Jackknife repeated replication or balanced repeated replication (BRR) rather than assuming simple random sampling formulas.
"""


def run_seed():
    # 1. Departments
    depts_data = [
        ("National Accounts Division", "NAD", "GDP, GVA, and macroeconomic aggregates"),
        ("Price Statistics Division", "PSD", "CPI, WPI, and inflation measurement"),
        ("Field Operations Division", "FOD", "Primary data collection and field surveys"),
        ("Survey Design & Research Division", "SDRD", "Sample design and methodology"),
        ("Data Informatics & IT Division", "DIID", "Data pipelines, AI, and digital governance"),
    ]
    depts = {}
    for name, code, desc in depts_data:
        obj, _ = Department.objects.get_or_create(code=code, defaults={"name": name, "description": desc})
        depts[code] = obj

    # 2. Designations
    desigs_data = [
        ("Statistical Officer", "SO", "Group B Gazetted", "Designs and supervises statistical surveys and data analysis"),
        ("Senior Statistical Officer", "SSO", "Group B Senior", "Leads division-level statistical operations and quality control"),
        ("Junior Statistical Investigator", "JSI", "Group B Non-Gazetted", "Conducts field data collection, validation, and tabulation"),
        ("Data Analyst", "DA", "Technical Cadre", "Builds analytical pipelines in Python/R and visualizations"),
    ]
    desigs = {}
    for title, code, grade, desc in desigs_data:
        obj, _ = Designation.objects.get_or_create(
            code=code, defaults={"title": title, "grade_level": grade, "description": desc}
        )
        desigs[code] = obj

    # 3. Competency Categories & Competencies
    cats_data = [
        ("Statistical Methods", "Probability, sampling, estimation, hypothesis testing and inference"),
        ("Data Management", "Data collection, cleaning, validation, quality control and databases"),
        ("Data Analysis", "Python, R, statistical modeling, visualization and interpretation"),
        ("Official Statistics", "National accounts, CPI, IIP, economic statistics and survey methodology"),
        ("Technology and Digital Skills", "AI, machine learning, automation, digital governance and cybersecurity"),
    ]
    cats = {}
    for name, desc in cats_data:
        obj, _ = CompetencyCategory.objects.get_or_create(name=name, defaults={"description": desc})
        cats[name] = obj

    comps_data = [
        ("Statistical Methods & Sampling", "STAT_METH", "Probability, stratified/multi-stage sampling, and estimation", "Statistical Methods"),
        ("Survey Design & Estimation", "SURV_DES", "Questionnaire design, sampling frames, weights, and variance estimation", "Official Statistics"),
        ("Data Cleaning & Quality Control", "DATA_MGMT", "Validation rules, imputation, outlier checks, and metadata standards", "Data Management"),
        ("Python / R Statistical Computing", "PY_R", "Data manipulation, Pandas/NumPy, and reproducible statistical scripts", "Data Analysis"),
        ("Data Visualization & Reporting", "DATA_VIZ", "Interactive dashboards, statistical charts, and clear policy communication", "Data Analysis"),
        ("National Accounts & Macro Indicators", "NAT_ACC", "GDP compilation, CPI, IIP, and macroeconomic time series", "Official Statistics"),
        ("AI & Digital Governance", "AI_DIGI", "Applied machine learning, automation, and responsible AI in government", "Technology and Digital Skills"),
    ]
    comps = {}
    for name, code, desc, cat_name in comps_data:
        obj, _ = Competency.objects.get_or_create(
            code=code, defaults={"name": name, "description": desc, "category": cats[cat_name]}
        )
        comps[code] = obj

    # 4. Role Competencies
    role_matrix = {
        "SO": [
            ("STAT_METH", 4, 1.5),
            ("DATA_MGMT", 4, 1.3),
            ("PY_R", 3, 1.2),
            ("DATA_VIZ", 4, 1.0),
            ("SURV_DES", 3, 1.4),
            ("NAT_ACC", 3, 1.1),
        ],
        "SSO": [
            ("STAT_METH", 5, 1.5),
            ("SURV_DES", 4, 1.4),
            ("DATA_MGMT", 4, 1.3),
            ("NAT_ACC", 4, 1.3),
            ("AI_DIGI", 3, 1.0),
        ],
        "JSI": [
            ("STAT_METH", 3, 1.3),
            ("DATA_MGMT", 4, 1.5),
            ("SURV_DES", 3, 1.2),
            ("DATA_VIZ", 3, 1.0),
        ],
        "DA": [
            ("PY_R", 4, 1.6),
            ("DATA_VIZ", 4, 1.4),
            ("DATA_MGMT", 4, 1.3),
            ("AI_DIGI", 4, 1.4),
            ("STAT_METH", 3, 1.1),
        ],
    }
    for d_code, items in role_matrix.items():
        for c_code, req_lvl, weight in items:
            RoleCompetency.objects.get_or_create(
                designation=desigs[d_code],
                competency=comps[c_code],
                defaults={"required_level": req_lvl, "importance_weight": weight},
            )

    # 5. Demo Users (2 simplified roles: employee and admin)
    users_spec = [
        ("admin", "admin@oss.gov.in", "Ananya", "Sharma", User.Role.ADMIN, "DIID", "SSO", "OSS-001"),
        ("employee", "employee@oss.gov.in", "Arjun", "Nair", User.Role.EMPLOYEE, "NAD", "SO", "OSS-104"),
        ("employee2", "priya.das@oss.gov.in", "Priya", "Das", User.Role.EMPLOYEE, "DIID", "DA", "OSS-118"),
    ]
    users = {}
    for uname, email, first, last, role, dpt_code, dsg_code, emp_code in users_spec:
        u, created = User.objects.get_or_create(
            username=uname,
            defaults={
                "email": email,
                "first_name": first,
                "last_name": last,
                "role": role,
                "employee_code": emp_code,
            },
        )
        if created:
            u.set_password("Password@123")
            if role == User.Role.ADMIN:
                u.is_staff = True
                u.is_superuser = True
            u.save()
        EmployeeProfile.objects.get_or_create(
            user=u,
            defaults={
                "department": depts[dpt_code],
                "designation": desigs[dsg_code],
                "location": "New Delhi",
                "years_of_experience": 4,
            },
        )
        users[uname] = u

    # 6. Initial Competency Scores for Demo Employee
    emp = users["employee"]
    initial_scores = [
        ("STAT_METH", 3, 68.0),
        ("DATA_MGMT", 2, 54.0),
        ("PY_R", 1, 35.0),
        ("DATA_VIZ", 4, 82.0),
        ("SURV_DES", 2, 56.0),
        ("NAT_ACC", 3, 65.0),
    ]
    for c_code, lvl, sc in initial_scores:
        ec, created = EmployeeCompetency.objects.get_or_create(
            employee=emp,
            competency=comps[c_code],
            defaults={
                "current_level": lvl,
                "score": sc,
                "assessment_source": "baseline",
                "last_assessed_at": timezone.now(),
            },
        )
        if created:
            CompetencyProgress.objects.create(
                employee=emp, competency=comps[c_code], score=sc, level=lvl, source="baseline"
            )

    emp2 = users["employee2"]
    for c_code, lvl, sc in [("PY_R", 3, 66.0), ("DATA_VIZ", 4, 84.0), ("DATA_MGMT", 3, 62.0), ("AI_DIGI", 2, 48.0)]:
        EmployeeCompetency.objects.get_or_create(
            employee=emp2,
            competency=comps[c_code],
            defaults={"current_level": lvl, "score": sc, "assessment_source": "baseline", "last_assessed_at": timezone.now()},
        )

    # 7. Internal Courses
    courses_spec = [
        ("Python Fundamentals for Statistical Officers", "Hands-on introduction to Python syntax, data structures, and Jupyter notebooks for official datasets.", "NSSTA Internal Academy", 4.0, "beginner", [("PY_R", 2, 1.0)]),
        ("Statistical Analysis using Python & Pandas", "Data cleaning, aggregation, survey weights, and hypothesis testing in Python.", "NSSTA Internal Academy", 8.0, "intermediate", [("PY_R", 4, 1.0), ("STAT_METH", 3, 0.8)]),
        ("Survey Data Quality & Imputation Workshop", "Practical techniques for edit checks, outlier detection, and hot-deck imputation.", "SDRD Training Cell", 5.0, "intermediate", [("DATA_MGMT", 4, 1.0), ("SURV_DES", 3, 0.7)]),
        ("Advanced Sampling & Variance Estimation", "Stratified multi-stage PPS sampling and Jackknife/BRR variance estimation.", "NSSTA Internal Academy", 6.5, "advanced", [("STAT_METH", 5, 1.0), ("SURV_DES", 4, 0.9)]),
        ("Data Visualization for Official Publications", "Designing accessible statistical charts and interactive dashboards.", "DIID Learning Lab", 4.5, "intermediate", [("DATA_VIZ", 4, 1.0)]),
        ("Macroeconomic Indicators: CPI, IIP & GDP", "Compilation methodologies for India's core economic statistics.", "NAD Capacity Unit", 6.0, "intermediate", [("NAT_ACC", 4, 1.0)]),
    ]
    for title, desc, prov, hrs, diff, mappings in courses_spec:
        course, _ = Course.objects.get_or_create(
            title=title,
            defaults={
                "description": desc,
                "provider": prov,
                "duration_hours": hrs,
                "difficulty": diff,
                "created_by": users["admin"],
            },
        )
        for c_code, tgt, wt in mappings:
            CourseCompetency.objects.get_or_create(
                course=course, competency=comps[c_code], defaults={"target_level": tgt, "relevance_weight": wt}
            )

    # 8. Sample iGOT Karmayogi Catalog (explicitly labeled as sample catalog)
    igot_spec = [
        ("IGOT-STAT-101", "Data-Driven Decision Making in Government", "Foundational course on leveraging official data pipelines for public policy decisions.", "https://igotkarmayogi.gov.in/", 3.5, "beginner", ["Data Management", "Policy"], ["DATA_MGMT", "DATA_VIZ"]),
        ("IGOT-PY-202", "Data Analysis with Pandas & Python", "Applied Python analytics for civil servants handling administrative and survey microdata.", "https://igotkarmayogi.gov.in/", 6.0, "intermediate", ["Python", "Analytics"], ["PY_R", "DATA_MGMT"]),
        ("IGOT-SURV-301", "Sample Survey Design & Field Quality Assurance", "End-to-end survey lifecycle management from sampling frame construction to tabulation.", "https://igotkarmayogi.gov.in/", 5.0, "intermediate", ["Survey Design", "Sampling"], ["SURV_DES", "STAT_METH"]),
        ("IGOT-AI-205", "AI & Machine Learning for Public Governance", "Introduction to responsible AI, document intelligence, and predictive analytics in ministries.", "https://igotkarmayogi.gov.in/", 4.0, "intermediate", ["AI", "Digital Governance"], ["AI_DIGI"]),
        ("IGOT-ECON-304", "National Accounts & Price Index Compilation", "Understanding System of National Accounts (SNA), CPI basket updates, and IIP.", "https://igotkarmayogi.gov.in/", 4.5, "intermediate", ["National Accounts", "CPI"], ["NAT_ACC"]),
    ]
    for cid, title, desc, url, hrs, diff, tags, comp_codes in igot_spec:
        ig, created = IGOTCourse.objects.get_or_create(
            course_id=cid,
            defaults={
                "title": title,
                "description": desc,
                "course_url": url,
                "duration_hours": hrs,
                "difficulty": diff,
                "competency_tags": tags,
                "is_sample_catalog": True,
            },
        )
        if created:
            for c_code in comp_codes:
                ig.competencies.add(comps[c_code])

    # 9. Sample Learning Document
    doc, doc_created = LearningDocument.objects.get_or_create(
        title="Statistical Sampling & Official Survey Methodology",
        defaults={
            "description": "NSSTA training reference on probability sampling, stratification, PPS, and imputation.",
            "uploaded_by": users["admin"],
            "department": depts["SDRD"],
            "file_type": "txt",
            "file_size": len(SAMPLE_DOCUMENT_TEXT.encode("utf-8")),
        },
    )
    if doc_created or not doc.file:
        doc.file.save("statistical_sampling_methodology.txt", ContentFile(SAMPLE_DOCUMENT_TEXT.encode("utf-8")), save=True)
        process_learning_document(doc)

    # 10. Question Bank & Approved Questions
    bank, _ = QuestionBank.objects.get_or_create(
        name="Official Statistics Core Question Bank",
        defaults={"description": "Approved questions for baseline and domain assessments.", "created_by": users["admin"]},
    )

    seed_questions = [
        ("STAT_METH", "medium", "Which sampling method divides a population into homogeneous subgroups before selecting samples from each subgroup?", {"A": "Simple random sampling", "B": "Stratified random sampling", "C": "Systematic sampling", "D": "Cluster sampling"}, "B", "Stratified random sampling partitions a heterogeneous population into homogeneous strata and draws independent samples from each stratum."),
        ("STAT_METH", "medium", "In large-scale household surveys, how are First-Stage Units (FSUs) commonly selected?", {"A": "Convenience selection", "B": "Probability Proportional to Size (PPS)", "C": "Snowball sampling", "D": "Quota sampling"}, "B", "FSUs such as villages or urban blocks are typically selected using Probability Proportional to Size (PPS)."),
        ("SURV_DES", "medium", "Which imputation technique replaces a missing value with an observed value from a respondent with similar auxiliary characteristics?", {"A": "Mean substitution", "B": "Listwise deletion", "C": "Hot-deck imputation", "D": "Zero-filling"}, "C", "Hot-deck imputation borrows observed responses from a matching donor record."),
        ("SURV_DES", "hard", "Which method is preferred for variance estimation in complex multi-stage surveys?", {"A": "Unweighted SRS formula", "B": "Jackknife or Balanced Repeated Replication (BRR)", "C": "Arithmetic range", "D": "Mode frequency"}, "B", "Replicate weight methods like Jackknife and BRR account for clustering and stratification."),
        ("DATA_MGMT", "easy", "What is the primary purpose of edit and validation rules during survey data processing?", {"A": "Increase sample size", "B": "Detect logical inconsistencies and out-of-range entries", "C": "Eliminate sampling frames", "D": "Replace field enumerators"}, "B", "Validation checks identify logical, range, and consistency errors before tabulation."),
        ("DATA_MGMT", "medium", "Incomplete coverage of target units in a sampling frame leads to which type of error?", {"A": "Under-coverage bias", "B": "Rounding error", "C": "Over-fitting", "D": "Multicollinearity"}, "A", "Missing population units in the frame cause systematic under-coverage bias."),
        ("PY_R", "easy", "In Python's pandas library, which function is used to compute group-level summary statistics?", {"A": "df.groupby()", "B": "df.sort_index()", "C": "df.dropna()", "D": "df.to_json()"}, "A", "df.groupby() splits data into groups and applies aggregation functions."),
        ("PY_R", "medium", "Why are reproducible Python/R scripts preferred over manual spreadsheet edits in official statistics?", {"A": "They hide transformations", "B": "They provide an auditable, repeatable data pipeline", "C": "They remove metadata", "D": "They avoid version control"}, "B", "Scripted pipelines ensure transparency, auditability, and reproducibility."),
        ("DATA_VIZ", "easy", "Which chart is best suited to compare proficiency across multiple competency dimensions for one employee?", {"A": "Pie chart", "B": "Radar / Bar comparison chart", "C": "Scatter plot", "D": "Histogram"}, "B", "Radar and grouped bar charts clearly compare current vs. required levels across competencies."),
        ("NAT_ACC", "medium", "Which official price index tracks retail price changes experienced by households?", {"A": "IIP", "B": "Consumer Price Index (CPI)", "C": "GVA deflator", "D": "Repo rate"}, "B", "The Consumer Price Index (CPI) measures retail price changes for a representative basket of goods and services."),
    ]
    created_qs = []
    for c_code, diff, q_text, opts, ans, expl in seed_questions:
        q, q_created = Question.objects.get_or_create(
            question_bank=bank,
            question_text=q_text,
            defaults={
                "competency": comps[c_code],
                "document": doc,
                "question_type": "mcq",
                "difficulty": diff,
                "correct_answer": ans,
                "explanation": expl,
                "source_page": 1,
                "topic": comps[c_code].name,
                "approval_status": Question.ApprovalStatus.APPROVED,
                "created_by": users["admin"],
                "reviewed_by": users["admin"],
            },
        )
        if q_created:
            for k, v in opts.items():
                QuestionOption.objects.create(question=q, option_key=k, option_text=v, is_correct=(k == ans))
        created_qs.append(q)

    # 11. Baseline Assessment for Statistical Officer
    baseline, b_created = Assessment.objects.get_or_create(
        title="Baseline Competency Assessment — Statistical Officer",
        defaults={
            "description": "Evaluates Statistical Methods, Survey Design, Data Management, Python/R, Data Visualization, and National Accounts.",
            "assessment_type": Assessment.AssessmentType.BASELINE,
            "designation": desigs["SO"],
            "time_limit_minutes": 25,
            "passing_score": 60.0,
            "updates_competency": True,
            "is_published": True,
            "created_by": users["admin"],
        },
    )
    if b_created:
        for idx, q in enumerate(created_qs, start=1):
            AssessmentQuestion.objects.create(assessment=baseline, question=q, order=idx, marks=1.0)

    # 12. Sample Enrollment & Notifications
    first_course = Course.objects.first()
    if first_course:
        CourseEnrollment.objects.get_or_create(
            employee=emp,
            course=first_course,
            defaults={"status": CourseEnrollment.Status.IN_PROGRESS, "progress_percent": 40.0},
        )

    if not Notification.objects.filter(user=emp).exists():
        Notification.objects.create(
            user=emp,
            notification_type=Notification.NotificationType.ASSESSMENT_ASSIGNED,
            title="Baseline Assessment Ready",
            message="Complete your Statistical Officer baseline assessment to refresh your competency gap report.",
            link=f"/assessments/{baseline.id}/take",
        )
        Notification.objects.create(
            user=emp,
            notification_type=Notification.NotificationType.RECOMMENDATION,
            title="New Personalized Course Recommendations",
            message="Python Fundamentals and Survey Data Quality courses match your top skill gaps.",
            link="/recommendations",
        )

    if not LearningActivity.objects.filter(employee=emp).exists():
        LearningActivity.objects.create(
            employee=emp,
            activity_type="baseline_completed",
            title="Initial competency profile calibrated for Statistical Officer",
        )
