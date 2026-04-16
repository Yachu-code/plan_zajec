import streamlit as st
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
from icalendar import Calendar
from datetime import datetime, timedelta
from collections import defaultdict
from dateutil import rrule

# ==========================================
# --- LOGIKA BIZNESOWA (NASZE KLASY OOP) ---
# ==========================================

class Lesson:
    def __init__(self, summary, start, end):
        self.title = str(summary)
        self.start_time = start
        self.end_time = end

    def get_duration_hours(self):
        diff = self.end_time - self.start_time
        duration_hours = diff.total_seconds() / 3600
        if self.start_time.minute == 15:
            duration_hours -= 0.25
        return max(0, duration_hours)

class UniversitySchedule:
    def __init__(self):
        self.lessons = []

    # ZMIANA: Zamiast ścieżki do pliku, przyjmujemy wczytaną zawartość (bajty z przeglądarki)
    def load_from_content(self, file_content, semester_start, semester_end):
        self.lessons = []
        gcal = Calendar.from_ical(file_content)

        # Datetime z kalendarza Streamlit nie mają stref czasowych, ale dla bezpieczeństwa dodajemy rzutowanie
        if isinstance(semester_start, datetime) is False:
             semester_start = datetime.combine(semester_start, datetime.min.time())
        if isinstance(semester_end, datetime) is False:
             semester_end = datetime.combine(semester_end, datetime.min.time())

        for component in gcal.walk():
            if component.name == "VEVENT":
                summary = component.get('summary', '')
                status = str(component.get('status', '')).upper()
                description = str(component.get('description', '')).lower()

                if status == 'CANCELLED' or 'odwołan' in str(summary).lower() or 'odwołan' in description:
                    continue

                start_dt = component.get('dtstart').dt
                end_dt = component.get('dtend').dt

                if isinstance(start_dt, datetime): start_dt = start_dt.replace(tzinfo=None)
                if isinstance(end_dt, datetime): end_dt = end_dt.replace(tzinfo=None)

                if isinstance(start_dt, datetime) and 'RRULE' in component:
                    rrule_str = component['RRULE'].to_ical().decode('utf-8')
                    rule = rrule.rrulestr(rrule_str, dtstart=start_dt)
                    occurrences = rule.between(semester_start, semester_end, inc=True)
                    duration = end_dt - start_dt
                    for occur in occurrences:
                        new_lesson = Lesson(summary, occur, occur + duration)
                        self.lessons.append(new_lesson)
                
                elif isinstance(start_dt, datetime) and semester_start <= start_dt <= semester_end:
                     new_lesson = Lesson(summary, start_dt, end_dt)
                     self.lessons.append(new_lesson)

class ScheduleAnalyzer:
    def __init__(self, schedule):
        self.schedule = schedule
        self.miesiace = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", 
                         "Lipiec", "Sierpień", "Wrzesień", "Październik", "Listopad", "Grudzień"]

    def calculate_subject_hours(self, subject_name, target_month):
        total_hours = 0.0
        for lesson in self.schedule.lessons:
            if subject_name.lower() in lesson.title.lower() and lesson.start_time.month == target_month:
                total_hours += lesson.get_duration_hours()
        return total_hours

    def plot_weekly_hours(self):
        weekly_hours_dict = defaultdict(float)
        for lesson in self.schedule.lessons:
            start_date = lesson.start_time.date()
            monday_of_week = start_date - timedelta(days=start_date.weekday())
            weekly_hours_dict[monday_of_week] += lesson.get_duration_hours()

        if not weekly_hours_dict: return False, None

        sorted_weeks = sorted(weekly_hours_dict.keys())
        hours_per_week = [weekly_hours_dict[week] for week in sorted_weeks]

        fig = plt.figure(figsize=(10, 5))
        plt.bar(sorted_weeks, hours_per_week, width=5, color='#4e79a7', edgecolor='black', align='edge')
        plt.gca().xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        plt.gca().xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO)) 
        plt.xlabel('Tydzień rozpoczynający się od (Poniedziałek)')
        plt.ylabel('Suma godzin')
        plt.title('Obciążenie zajęciami na uczelni', fontweight='bold')
        plt.xticks(rotation=45)
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.tight_layout()
        return True, fig

    def plot_monthly_pie_chart_enhanced(self, target_month):
        subject_hours = defaultdict(float)
        total_hours = 0.0

        for lesson in self.schedule.lessons:
            if lesson.start_time.month == target_month:
                title_clean = lesson.title.split('-')[0].strip()[:25] 
                subject_hours[title_clean] += lesson.get_duration_hours()
                total_hours += lesson.get_duration_hours()

        if not subject_hours: return False, total_hours, None

        labels = list(subject_hours.keys())
        sizes = list(subject_hours.values())
        total_month_hours = sum(sizes)
        formatted_labels = [f"{label}: {size:.1f}h ({size/total_month_hours*100:.1f}%)" for label, size in zip(labels, sizes)]

        fig, ax = plt.subplots(figsize=(10, 8), subplot_kw=dict(aspect="equal"))
        wedges, texts = ax.pie(sizes, wedgeprops=dict(width=0.5), startangle=-40) 

        bbox_props = dict(boxstyle="square,pad=0.3", fc="w", ec="k", lw=0.72)
        kw = dict(arrowprops=dict(arrowstyle="-"), bbox=bbox_props, zorder=0, va="center")

        for i, p in enumerate(wedges):
            ang = (p.theta2 - p.theta1)/2. + p.theta1
            y = np.sin(np.deg2rad(ang))
            x = np.cos(np.deg2rad(ang))
            horizontalalignment = {-1: "right", 1: "left"}[int(np.sign(x))]
            connectionstyle = f"angle,angleA=0,angleB={ang}"
            kw["arrowprops"].update({"connectionstyle": connectionstyle})
            ax.annotate(formatted_labels[i], xy=(x, y), xytext=(1.35*np.sign(x), 1.4*y),
                        horizontalalignment=horizontalalignment, **kw)

        nazwa_miesiaca = self.miesiace[target_month - 1]
        ax.set_title(f'Struktura zajęć: {nazwa_miesiaca} (Suma: {total_hours:.1f}h)', fontweight='bold', fontsize=14)
        fig.subplots_adjust(left=0.1, right=0.9, top=0.9, bottom=0.1)
        return True, total_hours, fig


# ==========================================
# --- INTERFEJS UŻYTKOWNIKA (STREAMLIT)  ---
# ==========================================

# Ustawienia strony
st.set_page_config(page_title="Analizator Planu", layout="wide", page_icon="📅")

st.title("🎓 Analizator Planu Uczelnianego")
st.markdown("Wgraj swój plan w formacie `.ics` i sprawdź statystyki.")

# --- PANEL BOCZNY (Sidebar) ---
st.sidebar.header("⚙️ Ustawienia")

start_date = st.sidebar.date_input("Początek semestru", datetime(2026, 2, 1))
end_date = st.sidebar.date_input("Koniec semestru", datetime(2026, 6, 30))

uploaded_file = st.sidebar.file_uploader("Wgraj plik .ics", type=['ics'])

st.sidebar.divider()
st.sidebar.subheader("Dane do analizy")
subject_input = st.sidebar.text_input("Przedmiot (np. Metrologia)", "Metrologia")

miesiace = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", 
            "Lipiec", "Sierpień", "Wrzesień", "Październik", "Listopad", "Grudzień"]
selected_month = st.sidebar.selectbox("Wybierz miesiąc", miesiace, index=3) # Domyślnie Kwiecień
month_number = miesiace.index(selected_month) + 1

# --- OBSŁUGA PLIKU I WYŚWIETLANIE ---
if uploaded_file is not None:
    # Inicjalizacja klas
    schedule = UniversitySchedule()
    # Wczytujemy plik bezpośrednio z pamięci!
    schedule.load_from_content(uploaded_file.read(), start_date, end_date)
    analyzer = ScheduleAnalyzer(schedule)

    st.success(f"Pomyślnie załadowano plan zajęć! Wykryto {len(schedule.lessons)} zajęć w tym semestrze.")

    # Tworzymy 3 zakładki jak w profesjonalnej aplikacji
    tab1, tab2, tab3 = st.tabs(["📝 Raport", "📊 Wykres Tygodniowy", "🍩 Wykres Kołowy"])

    with tab1:
        st.subheader(f"Raport dla przedmiotu: {subject_input}")
        hours = analyzer.calculate_subject_hours(subject_input, month_number)
        st.metric(label=f"Suma godzin w miesiącu ({selected_month})", value=f"{hours:.2f}h")

    with tab2:
        st.subheader("Jak wygląda obciążenie w poszczególnych tygodniach?")
        success, fig_weekly = analyzer.plot_weekly_hours()
        if success:
            st.pyplot(fig_weekly)
        else:
            st.warning("Brak zajęć w wybranym przedziale czasu.")

    with tab3:
        st.subheader(f"Struktura zajęć w miesiącu: {selected_month}")
        success, total, fig_pie = analyzer.plot_monthly_pie_chart_enhanced(month_number)
        if success:
            st.pyplot(fig_pie)
        else:
            st.warning(f"Brak zajęć w miesiącu: {selected_month}.")

else:
    st.info("👈 Wgraj plik z planem zajęć w panelu po lewej stronie, aby rozpocząć analizę.")
