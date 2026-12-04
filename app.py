import streamlit as st
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime, date, time
import plotly.express as px

st.set_page_config(page_title="CareCapacity | Hospital Analytics", page_icon="🏥", layout="wide")
ROOT = Path(__file__).parent
DB = ROOT / "hospital_capacity.db"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

# Synthetic demonstration data only. No real patient information.
def seed_csvs():
    appointments = pd.DataFrame([
        ["A001","2026-11-24","09:00","09:25","Cardiology","Dr. Mehta","Scheduled"],
        ["A002","2026-11-24","09:30","10:10","Cardiology","Dr. Mehta","Completed"],
        ["A003","2026-11-24","10:00","10:20","Pediatrics","Dr. Shah","Completed"],
        ["A004","2026-11-24","10:30","11:05","Orthopedics","Dr. Rao","Completed"],
        ["A005","2026-11-24","11:00","11:15","Cardiology","Dr. Mehta","Completed"],
        ["A006","2026-11-25","09:00","09:45","Pediatrics","Dr. Shah","Completed"],
        ["A007","2026-11-25","09:30","10:00","Orthopedics","Dr. Rao","Completed"],
        ["A008","2026-11-25","10:00","10:50","Cardiology","Dr. Mehta","Completed"],
        ["A009","2026-11-25","10:30","10:35","Pediatrics","Dr. Shah","Cancelled"],
        ["A010","2026-11-26","09:00","09:30","Orthopedics","Dr. Rao","Completed"],
        ["A011","2026-11-26","09:30","10:20","Cardiology","Dr. Mehta","Completed"],
        ["A012","2026-11-26","10:00","10:40","Pediatrics","Dr. Shah","Completed"],
        ["A013","2026-11-26","10:30","11:10","Orthopedics","Dr. Rao","Completed"],
        ["A014","2026-11-26","11:00","11:20","Cardiology","Dr. Mehta","Completed"],
        ["A015","2026-11-27","09:00","09:40","Pediatrics","Dr. Shah","Completed"],
        ["A016","2026-11-27","09:30","10:05","Orthopedics","Dr. Rao","Completed"],
        ["A017","2026-11-27","10:00","10:45","Cardiology","Dr. Mehta","Completed"],
        ["A018","2026-11-27","10:30","10:55","Pediatrics","Dr. Shah","Completed"],
    ], columns=["appointment_id","date","scheduled_time","actual_time","department","doctor","status"])
    beds = pd.DataFrame([
        ["2026-11-24","Cardiology",30,24,21],["2026-11-24","Pediatrics",25,18,16],["2026-11-24","Orthopedics",20,17,15],
        ["2026-11-25","Cardiology",30,28,25],["2026-11-25","Pediatrics",25,22,20],["2026-11-25","Orthopedics",20,19,18],
        ["2026-11-26","Cardiology",30,29,26],["2026-11-26","Pediatrics",25,23,21],["2026-11-26","Orthopedics",20,20,19],
        ["2026-11-27","Cardiology",30,26,23],["2026-11-27","Pediatrics",25,20,18],["2026-11-27","Orthopedics",20,18,16],
    ], columns=["date","department","bed_capacity","occupied_beds","staffed_beds"])
    doctors = pd.DataFrame([
        ["Dr. Mehta","Cardiology",8],["Dr. Shah","Pediatrics",7],["Dr. Rao","Orthopedics",6],
        ["Dr. Iyer","Cardiology",6],["Dr. Kulkarni","Pediatrics",5],["Dr. Desai","Orthopedics",5]
    ], columns=["doctor","department","daily_appointment_capacity"])
    for name,df in [("appointments.csv",appointments),("bed_capacity.csv",beds),("doctor_roster.csv",doctors)]:
        p=DATA/name
        if not p.exists(): df.to_csv(p,index=False)

def db():
    con=sqlite3.connect(DB,check_same_thread=False)
    con.execute("""CREATE TABLE IF NOT EXISTS appointments(
      appointment_id TEXT PRIMARY KEY, date TEXT NOT NULL, scheduled_time TEXT NOT NULL,
      actual_time TEXT, department TEXT NOT NULL, doctor TEXT NOT NULL, status TEXT NOT NULL)""")
    return con

def clean_and_load():
    ap=pd.read_csv(DATA/"appointments.csv")
    ap=ap.drop_duplicates(subset=["appointment_id"])
    ap=ap.dropna(subset=["appointment_id","date","scheduled_time","department","doctor","status"])
    ap["date"]=pd.to_datetime(ap["date"],errors="coerce").dt.strftime("%Y-%m-%d")
    ap=ap.dropna(subset=["date"])
    valid={"Scheduled","Completed","Cancelled","No-show"}
    ap=ap[ap.status.isin(valid)]
    con=db()
    ap.to_sql("appointments",con,if_exists="replace",index=False)
    # recreate primary key after replace and safely establish unique IDs
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_appt_id ON appointments(appointment_id)")
    con.commit(); con.close()
    pd.read_csv(DATA/"bed_capacity.csv").drop_duplicates().to_csv(DATA/"cleaned_bed_capacity.csv",index=False)
    ap.to_csv(DATA/"cleaned_appointments.csv",index=False)
    pd.read_csv(DATA/"doctor_roster.csv").drop_duplicates(subset=["doctor"]).to_csv(DATA/"cleaned_doctor_roster.csv",index=False)

seed_csvs()
con=db()
count=con.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
con.close()
if count==0:
    clean_and_load()

st.title("🏥 CareCapacity")
st.caption("Hospital Capacity & Appointment Bottleneck Analysis | Synthetic demo data")
with st.sidebar:
    st.header("Navigation")
    page=st.radio("Go to",["Dashboard","Appointments (CRUD)","Data quality & reports","About project"])
    st.divider()
    if st.button("↻ Reload / clean sample data",use_container_width=True):
        clean_and_load()
        st.success("Sample data cleaned and loaded.")
        st.rerun()

con=db()
df=pd.read_sql_query("SELECT * FROM appointments",con)
con.close()
if not df.empty:
    df["date"]=pd.to_datetime(df["date"],errors="coerce")
    df["scheduled_dt"]=pd.to_datetime(df["date"].dt.strftime("%Y-%m-%d")+" "+df["scheduled_time"],errors="coerce")
    df["actual_dt"]=pd.to_datetime(df["date"].dt.strftime("%Y-%m-%d")+" "+df["actual_time"].fillna(""),errors="coerce")
    df["delay_min"]=((df["actual_dt"]-df["scheduled_dt"]).dt.total_seconds()/60).clip(lower=0)
    df["delay_min"]=df["delay_min"].fillna(0)
    df["monthday"]=df["date"].dt.strftime("%d %b")

if page=="Dashboard":
    st.subheader("Operations snapshot")
    if df.empty:
        st.info("No appointment records yet. Add one in the Appointments section.")
    else:
        total=len(df); completed=(df.status=="Completed").sum()
        avg_delay=df.loc[df.status=="Completed","delay_min"].mean()
        beds=pd.read_csv(DATA/"bed_capacity.csv")
        beds["utilization"]=beds["occupied_beds"]/beds["bed_capacity"]*100
        c1,c2,c3,c4=st.columns(4)
        c1.metric("Appointments",total)
        c2.metric("Completed",int(completed))
        c3.metric("Avg. appointment delay",f"{avg_delay:.0f} min")
        c4.metric("Peak bed utilization",f"{beds.utilization.max():.1f}%")
        left,right=st.columns(2)
        with left:
            st.markdown("#### Appointment delay by department")
            delays=df[df.status=="Completed"].groupby("department",as_index=False).delay_min.mean()
            fig=px.bar(delays,x="department",y="delay_min",labels={"department":"Department","delay_min":"Average delay (minutes)"},text_auto=".0f")
            fig.update_layout(yaxis_title="Average delay (minutes)",xaxis_title="Department")
            st.plotly_chart(fig,use_container_width=True)
        with right:
            st.markdown("#### Bed capacity utilization")
            fig=px.line(beds,x="date",y="utilization",color="department",markers=True,labels={"date":"Date","utilization":"Occupied beds (%)","department":"Department"})
            fig.add_hline(y=85,line_dash="dash",annotation_text="85% review threshold")
            fig.update_layout(yaxis_title="Utilization (%)",xaxis_title="Date")
            st.plotly_chart(fig,use_container_width=True)
        st.markdown("#### Department overview")
        dept=df.groupby("department").agg(Appointments=("appointment_id","count"),Completed=("status",lambda s:(s=="Completed").sum()),Average_delay_min=("delay_min","mean")).reset_index()
        st.dataframe(dept.round(1),use_container_width=True,hide_index=True)
        st.warning("This is an operational planning demo using synthetic data. High utilization or delay is a review signal, not a clinical recommendation.")

elif page=="Appointments (CRUD)":
    st.subheader("Appointment records")
    st.caption("Create, view, edit and delete demo appointments. Use synthetic information only.")
    with st.expander("➕ Add appointment",expanded=True):
        with st.form("add_form"):
            a,b,c=st.columns(3)
            aid=a.text_input("Appointment ID (unique)")
            d=b.date_input("Date",value=date.today())
            sched=c.time_input("Scheduled time",value=time(9,0))
            e,f,g=st.columns(3)
            actual=e.time_input("Actual time (optional)",value=time(9,0))
            dep=f.selectbox("Department",["Cardiology","Pediatrics","Orthopedics","Neurology","General Medicine"])
            doc=g.text_input("Doctor",value="Dr. Demo")
            status=st.selectbox("Status",["Scheduled","Completed","Cancelled","No-show"])
            submitted=st.form_submit_button("Add appointment")
            if submitted:
                if not aid.strip() or not doc.strip(): st.error("Appointment ID and doctor are required.")
                else:
                    try:
                        con=db()
                        con.execute("INSERT INTO appointments VALUES(?,?,?,?,?,?,?)",(aid.strip(),d.isoformat(),sched.strftime("%H:%M"),actual.strftime("%H:%M") if status=="Completed" else None,dep,doc.strip(),status))
                        con.commit();con.close()
                        st.success("Appointment added.");st.rerun()
                    except sqlite3.IntegrityError: st.error("That appointment ID already exists.")
    con=db()
    rows=pd.read_sql_query("SELECT * FROM appointments ORDER BY date,scheduled_time",con)
    con.close()
    st.dataframe(rows,use_container_width=True,hide_index=True)
    st.markdown("#### Update or delete")
    if not rows.empty:
        chosen=st.selectbox("Select appointment ID",rows.appointment_id.tolist())
        rec=rows[rows.appointment_id==chosen].iloc[0]
        with st.form("edit_form"):
            x,y,z=st.columns(3)
            newdate=x.date_input("Edit date",value=pd.to_datetime(rec.date).date())
            newtime=y.time_input("Edit scheduled time",value=pd.to_datetime(rec.scheduled_time).time())
            newstatus=z.selectbox("Edit status",["Scheduled","Completed","Cancelled","No-show"],index=["Scheduled","Completed","Cancelled","No-show"].index(rec.status))
            newactual=st.text_input("Actual time (HH:MM, optional)",value=str(rec.actual_time or ""))
            if st.form_submit_button("Save changes"):
                con=db();con.execute("UPDATE appointments SET date=?,scheduled_time=?,actual_time=?,status=? WHERE appointment_id=?",(newdate.isoformat(),newtime.strftime("%H:%M"),newactual.strip() or None,newstatus,chosen));con.commit();con.close()
                st.success("Record updated.");st.rerun()
        if st.button("🗑️ Delete selected appointment"):
            con=db();con.execute("DELETE FROM appointments WHERE appointment_id=?",(chosen,));con.commit();con.close();st.success("Deleted.");st.rerun()

elif page=="Data quality & reports":
    st.subheader("Data quality checks")
    ap=pd.read_csv(DATA/"appointments.csv")
    beds=pd.read_csv(DATA/"bed_capacity.csv")
    doctors=pd.read_csv(DATA/"doctor_roster.csv")
    report=pd.DataFrame([
        ["Appointments",len(ap),ap.duplicated(subset=["appointment_id"]).sum(),int(ap.isna().any(axis=1).sum())],
        ["Bed capacity",len(beds),beds.duplicated().sum(),int(beds.isna().any(axis=1).sum())],
        ["Doctor roster",len(doctors),doctors.duplicated(subset=["doctor"]).sum(),int(doctors.isna().any(axis=1).sum())],
    ],columns=["Dataset","Rows","Duplicate rows/IDs","Rows with missing values"])
    st.dataframe(report,use_container_width=True,hide_index=True)
    st.markdown("#### Capacity pressure flags")
    beds["utilization_pct"]=beds.occupied_beds/beds.bed_capacity*100
    flagged=beds[beds.utilization_pct>=85].copy()
    if flagged.empty: st.success("No departments crossed the 85% sample review threshold.")
    else: st.dataframe(flagged.round(1),use_container_width=True,hide_index=True)
    st.download_button("Download cleaned appointments CSV",df.drop(columns=["scheduled_dt","actual_dt","delay_min","monthday"],errors="ignore").to_csv(index=False),"cleaned_appointments.csv","text/csv")
    st.download_button("Download capacity report CSV",beds.to_csv(index=False),"capacity_report.csv","text/csv")

else:
    st.subheader("Mini-project overview")
    st.write("**Problem:** Hospital teams need a consistent view of appointment delays and bed-capacity pressure across departments.")
    st.write("**What this prototype does:**")
    st.markdown("- Uses three small synthetic CSV files: appointments, bed capacity and doctor roster.\n- Removes duplicate IDs/rows and records with missing required fields.\n- Stores appointment records in SQLite.\n- Provides CRUD operations, summary KPIs, labelled charts and capacity review flags.")
    st.write("**Key calculations:**")
    st.markdown("- Appointment delay = max(actual time − scheduled time, 0), in minutes.\n- Bed utilization = occupied beds ÷ bed capacity × 100.\n- Capacity review flag = utilization at or above 85% (demo threshold).")
    st.write("**Limitations:** The sample data is synthetic and small. The dashboard supports operational review only and does not make diagnosis or treatment recommendations.")
    st.info("For tomorrow's presentation: show Dashboard → CRUD (add/edit/delete) → Data quality & reports → explain the two formulas.")
