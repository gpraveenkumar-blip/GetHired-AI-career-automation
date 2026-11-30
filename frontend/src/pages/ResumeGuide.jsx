import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, CheckCircle2, GraduationCap, ShieldCheck, WandSparkles } from "lucide-react";
import { PageHeader } from "../components/UI.jsx";

const sections = [
  {
    number: "01",
    title: "Personal information",
    detail: "Place your full name prominently, followed by professional contact details and relevant profile links.",
    points: ["Use a professional email address and a reachable phone number.", "Add your location, LinkedIn, GitHub and portfolio when relevant.", "A photograph is optional; do not add one unless it is needed for the role or requested."]
  },
  {
    number: "02",
    title: "Career objective or professional summary",
    detail: "Freshers should use a focused career objective. Experienced candidates should use a professional summary.",
    points: ["Mention the target role and the strongest relevant evidence from your profile.", "Keep it concise and specific to the opportunity.", "Avoid generic claims, clichés and unsupported statements."]
  },
  {
    number: "03",
    title: "Educational qualifications",
    detail: "Arrange your education from the highest qualification to the lower qualifications.",
    points: ["Include degree, institution, university where relevant, dates and CGPA/percentage when available.", "Support three or more education entries when you have them.", "Never add a qualification, grade or graduation year that you cannot verify."]
  },
  {
    number: "04",
    title: "Technical and soft skills",
    detail: "Keep technical skills and soft skills separate, and list only skills you genuinely know.",
    points: ["Group technical skills into programming, IT/core skills, frameworks, tools and databases.", "Include relevant soft skills such as communication, teamwork or leadership only when you can support them.", "Be prepared to explain every skill you include during an interview."]
  },
  {
    number: "05",
    title: "Internship and work experience",
    detail: "Clearly describe the type of experience, your role, organization, duration and contribution.",
    points: ["Distinguish full-time work, paid/unpaid internships, PPO internships, training and project-based work.", "Use concise bullets that begin with strong action verbs.", "A useful structure is: action verb + task + technology or method + result.", "Use numbers and measurable outcomes only when they are true and supported."]
  },
  {
    number: "06",
    title: "Projects",
    detail: "Show what you built, the technologies used and your individual contribution.",
    points: ["Include project title, duration, short description, technologies and your role.", "Explain responsibilities and outcomes in short bullet points.", "Add GitHub or live-demo links when available and relevant.", "Do not describe a planned feature as an implemented feature."]
  },
  {
    number: "07",
    title: "Achievements and certifications",
    detail: "Use this section for verified academic, technical and professional accomplishments.",
    points: ["Include certifications from platforms such as Coursera, Udemy or NPTEL when completed.", "Add academic awards, topper achievements, workshops, paper presentations, project exhibitions and poster/PPT presentations.", "Include issuing organization, date and credential link when available."]
  },
  {
    number: "08",
    title: "Extracurricular activities",
    detail: "Include relevant activities that demonstrate initiative, collaboration or communication.",
    points: ["Examples include sports, singing, dancing, cultural activities, volunteering and event organization.", "Mention hosting, speaking or leadership responsibilities when applicable.", "Add the event, organization, participation or award details only when accurate."]
  }
];

const checklist = [
  "Use a simple, single-column layout with standard section headings.",
  "Use readable fonts, consistent spacing, alignment and bullet formatting.",
  "Avoid complex tables, multiple columns, decorative graphics and skill-rating bars.",
  "Avoid large paragraphs, spelling mistakes, grammatical errors and repeated action verbs.",
  "Use job-description keywords naturally, but only where your experience supports them.",
  "Keep different resume versions for different job profiles and update them regularly.",
  "Check that text in the exported PDF can be selected and copied."
];

export default function ResumeGuide() {
  return (
    <div>
      <PageHeader
        title="ATS Resume Writing Guide"
        description="A practical guide based on your classroom notes. Follow the sections, then build a resume from your verified career profile."
      />

      <div className="mb-6 grid gap-4 md:grid-cols-3">
        <Link to="/profile" className="card group">
          <GraduationCap className="h-5 w-5 text-brand-600" />
          <h3 className="mt-2 font-semibold">Build your career profile</h3>
          <p className="mt-1 text-sm text-slate-600">Add your education, skills, internship, projects and achievements.</p>
          <span className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-brand-600">Open profile <ArrowRight className="h-4 w-4" /></span>
        </Link>
        <Link to="/resume" className="card group">
          <WandSparkles className="h-5 w-5 text-brand-600" />
          <h3 className="mt-2 font-semibold">Create or tailor a resume</h3>
          <p className="mt-1 text-sm text-slate-600">Generate a role-specific resume and review proposed changes before saving.</p>
          <span className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-brand-600">Open resume builder <ArrowRight className="h-4 w-4" /></span>
        </Link>
        <Link to="/jobs" className="card group">
          <BookOpen className="h-5 w-5 text-brand-600" />
          <h3 className="mt-2 font-semibold">Understand a job description</h3>
          <p className="mt-1 text-sm text-slate-600">Identify required skills, preferred skills and gaps before tailoring.</p>
          <span className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-brand-600">Open job analyzer <ArrowRight className="h-4 w-4" /></span>
        </Link>
      </div>

      <div className="card mb-6">
        <div className="flex items-start gap-3">
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
          <div>
            <h3 className="font-semibold text-slate-900">One rule comes before every resume rule</h3>
            <p className="mt-1 text-sm leading-6 text-slate-600">Your resume is a factual record of your education, skills and work. Do not add a technology, achievement, certification, date or metric just because it appears in a job description. Add a skill only when you can explain it in an interview.</p>
          </div>
        </div>
      </div>

      <div className="space-y-4">
        {sections.map((item) => (
          <section key={item.number} className="card">
            <div className="flex items-start gap-3">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-brand-50 text-sm font-bold text-brand-700">{item.number}</span>
              <div className="min-w-0">
                <h3 className="font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-1 text-sm text-slate-600">{item.detail}</p>
                <ul className="mt-3 space-y-2">
                  {item.points.map((point) => (
                    <li key={point} className="flex gap-2 text-sm leading-6 text-slate-700">
                      <CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-emerald-600" />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </section>
        ))}
      </div>

      <section className="card mt-6">
        <h3 className="font-semibold text-slate-900">Final ATS-friendly resume checklist</h3>
        <ul className="mt-3 grid gap-3 md:grid-cols-2">
          {checklist.map((item) => (
            <li key={item} className="flex gap-2 text-sm leading-6 text-slate-700">
              <CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-emerald-600" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-xs text-slate-500">ATS systems differ. This checklist improves readability and parsing compatibility; it cannot guarantee an employer's screening result.</p>
      </section>
    </div>
  );
}
