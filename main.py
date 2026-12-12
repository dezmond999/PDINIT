import sys, sqlite3, os, tempfile
from pathlib import Path
from datetime import date, datetime, timedelta
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont, QTextCharFormat, QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget, QLineEdit, QTextEdit, QComboBox,
    QDateEdit, QDialog, QFormLayout, QMessageBox, QGridLayout,
    QListWidget, QListWidgetItem, QCalendarWidget, QSplitter
)

BASE_DIR = Path(__file__).resolve().parent
DB = BASE_DIR / "lifeflow.db"
STATUSES = ["К выполнению", "В работе", "Выполнено"]

STYLE = """
QWidget { background:#10131b; color:#edf0f7; font-family:'Segoe UI'; font-size:14px; }
QFrame#Sidebar { background:#171b26; border-right:1px solid #292f40; }
QLabel#Brand { font-size:23px; font-weight:800; color:#8b9cff; padding:8px 4px 22px; }
QLabel#PageTitle { font-size:27px; font-weight:750; color:#ffffff; }
QLabel#Muted { color:#929bb0; }
QPushButton { background:#242a39; border:1px solid #343c50; border-radius:9px; padding:10px 14px; color:#e9edfa; }
QPushButton:hover { background:#30394e; border-color:#6879c9; }
QPushButton#Nav { text-align:left; padding:12px 14px; background:transparent; border:0; color:#aeb7cb; }
QPushButton#Nav:checked { background:#293252; color:#ffffff; font-weight:700; }
QPushButton#Primary { background:#6878e8; border:0; color:white; font-weight:700; }
QPushButton#Primary:hover { background:#7888fa; }
QLineEdit, QTextEdit, QComboBox, QDateEdit { background:#1b2130; border:1px solid #343d52; border-radius:8px; padding:9px; selection-background-color:#6878e8; }
QComboBox QAbstractItemView { background:#1b2130; selection-background-color:#6878e8; }
QFrame#Panel { background:#191f2d; border:1px solid #2b3346; border-radius:14px; }
QLabel#Metric { font-size:28px; font-weight:800; color:#ffffff; }
QLabel#MetricCaption { color:#929bb0; }
QListWidget { background:transparent; border:0; }
QListWidget::item { background:#202738; border:1px solid #303a50; border-radius:9px; padding:10px; margin:4px 0; }
QListWidget::item:selected { background:#303d69; border-color:#7888fa; }
QCalendarWidget QWidget { background:#191f2d; alternate-background-color:#202738; color:#edf0f7; }
QCalendarWidget QToolButton { background:#242a39; border:0; border-radius:7px; padding:7px; }
QCalendarWidget QSpinBox { background:#1b2130; }
QCalendarWidget QAbstractItemView:enabled { selection-background-color:#6878e8; selection-color:white; }
QScrollArea { border:0; background:transparent; }
"""

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("""CREATE TABLE IF NOT EXISTS projects(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            description TEXT DEFAULT '', color TEXT DEFAULT '#6878e8')""")
        c.execute("""CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            description TEXT DEFAULT '', project_id INTEGER,
            status TEXT DEFAULT 'К выполнению', priority TEXT DEFAULT 'Средний',
            due_date TEXT, created_at TEXT DEFAULT CURRENT_DATE,
            FOREIGN KEY(project_id) REFERENCES projects(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS task_archive(
            id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER NOT NULL UNIQUE,
            title TEXT NOT NULL, description TEXT DEFAULT '', project_name TEXT,
            priority TEXT, due_date TEXT, completed_at TEXT NOT NULL)""")
        if c.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            c.execute("INSERT INTO projects(name,description) VALUES(?,?)", ("Учёба","Учебные задачи и проекты"))
            c.execute("INSERT INTO projects(name,description) VALUES(?,?)", ("Контент","Идеи и задачи для создания контента"))
            c.execute("INSERT INTO projects(name,description) VALUES(?,?)", ("Личная жизнь","Повседневные планы"))
            ids = [r["id"] for r in c.execute("SELECT id FROM projects").fetchall()]
            samples = [
                ("Подготовить план курсовой","Разбить работу на этапы",ids[0],"В работе","Высокий",(date.today()+timedelta(days=2)).isoformat()),
                ("Изучить тему следующей пары","Подготовить краткие заметки",ids[0],"К выполнению","Средний",(date.today()+timedelta(days=4)).isoformat()),
                ("Продумать идею ролика","Собрать идеи для видео",ids[1],"К выполнению","Средний",(date.today()+timedelta(days=5)).isoformat()),
                ("Настроить рабочее место","Навести порядок",ids[2],"Выполнено","Низкий",date.today().isoformat())
            ]
            c.executemany("INSERT INTO tasks(title,description,project_id,status,priority,due_date) VALUES(?,?,?,?,?,?)", samples)

def panel():
    p=QFrame(); p.setObjectName("Panel"); return p

class TaskDialog(QDialog):
    def __init__(self, parent=None, task=None, project_id=None):
        super().__init__(parent); self.task=task
        self.setWindowTitle("Задача" if task else "Новая задача"); self.setMinimumWidth(440)
        lay=QVBoxLayout(self); form=QFormLayout()
        self.title=QLineEdit(task["title"] if task else "")
        self.desc=QTextEdit(); self.desc.setFixedHeight(75)
        if task: self.desc.setPlainText(task["description"] or "")
        self.project=QComboBox()
        with db() as c: projects=c.execute("SELECT id,name FROM projects ORDER BY name").fetchall()
        self.project.addItem("Без проекта",None)
        for p in projects: self.project.addItem(p["name"],p["id"])
        selected_id=task["project_id"] if task else project_id
        if selected_id is not None:
            ix=self.project.findData(selected_id)
            if ix>=0: self.project.setCurrentIndex(ix)
        self.status=QComboBox(); self.status.addItems(STATUSES)
        self.priority=QComboBox(); self.priority.addItems(["Низкий","Средний","Высокий"])
        self.due=QDateEdit(); self.due.setCalendarPopup(True); self.due.setDisplayFormat("dd.MM.yyyy")
        initial=date.fromisoformat(task["due_date"]) if task and task["due_date"] else date.today()
        self.due.setDate(QDate(initial.year,initial.month,initial.day))
        if task: self.status.setCurrentText(task["status"]); self.priority.setCurrentText(task["priority"])
        form.addRow("Название",self.title); form.addRow("Описание",self.desc); form.addRow("Проект",self.project)
        form.addRow("Статус",self.status); form.addRow("Приоритет",self.priority); form.addRow("Срок",self.due); lay.addLayout(form)
        row=QHBoxLayout(); save=QPushButton("Сохранить"); save.setObjectName("Primary"); cancel=QPushButton("Отмена")
        row.addStretch(); row.addWidget(cancel); row.addWidget(save); lay.addLayout(row)
        save.clicked.connect(self.accept); cancel.clicked.connect(self.reject)
    def values(self):
        return (self.title.text().strip(),self.desc.toPlainText().strip(),self.project.currentData(),self.status.currentText(),self.priority.currentText(),self.due.date().toString("yyyy-MM-dd"))

class ProjectDialog(QDialog):
    def __init__(self,parent=None,project=None):
        super().__init__(parent); self.setWindowTitle("Проект" if project else "Новый проект")
        form=QFormLayout(self); self.name=QLineEdit(project["name"] if project else ""); self.desc=QLineEdit(project["description"] if project else "")
        form.addRow("Название",self.name); form.addRow("Описание",self.desc)
        row=QHBoxLayout(); save=QPushButton("Сохранить"); save.setObjectName("Primary"); cancel=QPushButton("Отмена"); row.addWidget(cancel); row.addWidget(save); form.addRow(row)
        save.clicked.connect(self.accept); cancel.clicked.connect(self.reject)

class LifeFlow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("LifeFlow — персональный Agile-планировщик"); self.resize(1280,840); self.setMinimumSize(1000,680)
        root=QWidget(); self.setCentralWidget(root); outer=QHBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        side=QFrame(); side.setObjectName("Sidebar"); side.setFixedWidth(220); sl=QVBoxLayout(side); sl.setContentsMargins(16,20,16,16)
        brand=QLabel("◈ LifeFlow"); brand.setObjectName("Brand"); sl.addWidget(brand); sl.addWidget(QLabel("WORKSPACE"))
        self.stack=QStackedWidget(); self.nav_buttons=[]
        pages=["Обзор","Проекты","Задачи","Kanban","Спринты","Календарь","Аналитика","Настройки"]
        for i,name in enumerate(pages):
            b=QPushButton(("▦  " if i==0 else "◇  ")+name); b.setObjectName("Nav"); b.setCheckable(True); b.clicked.connect(lambda checked=False,ix=i:self.navigate(ix)); sl.addWidget(b); self.nav_buttons.append(b)
        sl.addStretch(); sl.addWidget(QLabel("PERSONAL WORKSPACE")); sl.addWidget(QLabel("Локальный режим • SQLite",objectName="Muted")); outer.addWidget(side)
        content=QWidget(); cl=QVBoxLayout(content); cl.setContentsMargins(28,24,28,24); cl.setSpacing(18)
        top=QHBoxLayout(); self.heading=QLabel("Обзор"); self.heading.setObjectName("PageTitle"); top.addWidget(self.heading); top.addStretch()
        add=QPushButton("+ Новая задача"); add.setObjectName("Primary"); add.clicked.connect(self.add_task); top.addWidget(add); cl.addLayout(top)
        self.stack.addWidget(self.dashboard_page()); self.stack.addWidget(self.projects_page()); self.stack.addWidget(self.tasks_page()); self.stack.addWidget(self.kanban_page())
        self.stack.addWidget(self.placeholder_page("Спринты","Планирование недельных циклов будет расширено в следующей версии."))
        self.stack.addWidget(self.calendar_page())
        self.stack.addWidget(self.placeholder_page("Аналитика","Здесь будут собраны графики и показатели продуктивности."))
        self.stack.addWidget(self.placeholder_page("Настройки","Персонализация интерфейса и параметры приложения."))
        cl.addWidget(self.stack); outer.addWidget(content,1); self.nav_buttons[0].setChecked(True); self.refresh_all()

    def page_header(self,title,subtitle=""):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); t=QLabel(title); t.setObjectName("PageTitle"); l.addWidget(t)
        if subtitle: s=QLabel(subtitle); s.setObjectName("Muted"); l.addWidget(s)
        return w

    def dashboard_page(self):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); l.setSpacing(18); l.addWidget(QLabel("Ваш личный центр управления"))
        grid=QGridLayout(); grid.setSpacing(14); self.metrics=[]
        for i,cap in enumerate(["Всего задач","В работе","Выполнено","Просрочено"]):
            p=panel(); pl=QVBoxLayout(p); val=QLabel("0"); val.setObjectName("Metric"); c=QLabel(cap); c.setObjectName("MetricCaption"); pl.addWidget(val); pl.addWidget(c); grid.addWidget(p,0,i); self.metrics.append(val)
        l.addLayout(grid); row=QHBoxLayout(); p=panel(); pp=QVBoxLayout(p); pp.addWidget(QLabel("Ближайшие задачи")); self.upcoming=QListWidget(); pp.addWidget(self.upcoming); row.addWidget(p,2)
        p2=panel(); p2l=QVBoxLayout(p2); p2l.addWidget(QLabel("Фокус LifeFlow")); p2l.addWidget(QLabel("Планируйте небольшими шагами.\n\nРазбивайте большие цели на проекты,\nа проекты — на конкретные задачи.\n\nИспользуйте Kanban, чтобы видеть\nтекущий прогресс.",objectName="Muted")); row.addWidget(p2,1); l.addLayout(row); return w

    def projects_page(self):
        w=QWidget(); l=QVBoxLayout(w); bar=QHBoxLayout(); bar.addWidget(self.page_header("Проекты","Дважды щёлкните проект, чтобы открыть его содержимое.")); bar.addStretch()
        b=QPushButton("+ Добавить проект"); b.setObjectName("Primary"); b.clicked.connect(self.add_project); bar.addWidget(b); l.addLayout(bar)
        self.projects_list=QListWidget(); self.projects_list.itemDoubleClicked.connect(self.open_project); l.addWidget(self.projects_list)
        hint=QLabel("Внутри проекта доступны его задачи, прогресс и редактирование."); hint.setObjectName("Muted"); l.addWidget(hint); return w

    def tasks_page(self):
        w=QWidget(); l=QVBoxLayout(w); l.addWidget(self.page_header("Все задачи","Создавайте задачи, назначайте приоритеты и сроки.")); bar=QHBoxLayout()
        self.task_filter=QComboBox(); self.task_filter.addItems(["Все задачи"]+STATUSES); self.task_filter.currentTextChanged.connect(self.refresh_tasks); bar.addWidget(self.task_filter); bar.addStretch()
        edit=QPushButton("Изменить"); edit.clicked.connect(self.edit_selected_task); delete=QPushButton("Удалить"); delete.clicked.connect(self.delete_selected_task); bar.addWidget(edit); bar.addWidget(delete); l.addLayout(bar)
        self.tasks_list=QListWidget(); self.tasks_list.itemDoubleClicked.connect(lambda _:self.edit_selected_task()); l.addWidget(self.tasks_list); return w

    def kanban_page(self):
        w=QWidget(); l=QVBoxLayout(w); l.addWidget(self.page_header("Kanban-доска","Дважды щёлкните задачу для перехода на следующий этап.")); row=QHBoxLayout(); self.kanban_lists=[]
        for status in STATUSES:
            p=panel(); pl=QVBoxLayout(p); h=QLabel(status); h.setStyleSheet("font-weight:700;font-size:16px"); pl.addWidget(h); lst=QListWidget(); lst.itemDoubleClicked.connect(lambda item,s=status:self.kanban_change(item,s)); pl.addWidget(lst); self.kanban_lists.append(lst); row.addWidget(p)
        l.addLayout(row); hint=QLabel("После этапа «Выполнено» двойной щелчок отправляет задачу в архив, а не возвращает её в начало."); hint.setObjectName("Muted"); l.addWidget(hint); return w

    def calendar_page(self):
        w=QWidget(); l=QVBoxLayout(w); bar=QHBoxLayout(); bar.addWidget(self.page_header("Календарь","Задачи на ближайшие 12 месяцев. Даты с точками содержат задачи.")); bar.addStretch()
        export=QPushButton("Экспорт в календарь Windows (.ics)"); export.setObjectName("Primary"); export.clicked.connect(self.export_calendar); bar.addWidget(export); l.addLayout(bar)
        split=QSplitter(Qt.Horizontal); self.calendar=QCalendarWidget(); self.calendar.setGridVisible(True); today=QDate.currentDate(); self.calendar.setMinimumDate(today); self.calendar.setMaximumDate(today.addDays(365)); self.calendar.setSelectedDate(today); self.calendar.selectionChanged.connect(self.refresh_calendar_tasks); self.calendar.currentPageChanged.connect(lambda *_:self.mark_calendar_dates()); split.addWidget(self.calendar)
        right=panel(); rl=QVBoxLayout(right); self.calendar_day_title=QLabel("Задачи на выбранный день"); self.calendar_day_title.setStyleSheet("font-size:17px;font-weight:700"); rl.addWidget(self.calendar_day_title)
        self.calendar_tasks=QListWidget(); self.calendar_tasks.itemDoubleClicked.connect(self.open_calendar_task); rl.addWidget(self.calendar_tasks)
        row=QHBoxLayout(); add=QPushButton("+ Задача на эту дату"); add.setObjectName("Primary"); add.clicked.connect(self.add_task_for_calendar_date); row.addWidget(add); rl.addLayout(row); split.addWidget(right); split.setSizes([650,420]); l.addWidget(split,1)
        note=QLabel("Синхронизация без API: LifeFlow формирует стандартный файл .ics, который можно открыть или импортировать в приложение календаря Windows/Outlook."); note.setObjectName("Muted"); l.addWidget(note); return w

    def placeholder_page(self,title,desc):
        w=QWidget(); l=QVBoxLayout(w); l.addWidget(self.page_header(title,desc)); p=panel(); pl=QVBoxLayout(p); pl.addStretch(); icon=QLabel("✦"); icon.setAlignment(Qt.AlignCenter); icon.setStyleSheet("font-size:42px;color:#8795ff")
        msg=QLabel("Раздел подготовлен для дальнейшего развития"); msg.setAlignment(Qt.AlignCenter); msg.setStyleSheet("font-size:19px;font-weight:700"); sub=QLabel("В первой версии здесь доступен демонстрационный экран."); sub.setObjectName("Muted"); sub.setAlignment(Qt.AlignCenter)
        pl.addWidget(icon); pl.addWidget(msg); pl.addWidget(sub); pl.addStretch(); l.addWidget(p,1); return w

    def navigate(self,ix):
        self.stack.setCurrentIndex(ix); self.heading.setText(["Обзор","Проекты","Задачи","Kanban","Спринты","Календарь","Аналитика","Настройки"][ix])
        for i,b in enumerate(self.nav_buttons): b.setChecked(i==ix)
        self.refresh_all()

    def refresh_all(self):
        self.refresh_metrics(); self.refresh_tasks(); self.refresh_projects(); self.refresh_kanban(); self.refresh_upcoming()
        if hasattr(self,"calendar"): self.mark_calendar_dates(); self.refresh_calendar_tasks()

    def refresh_metrics(self):
        with db() as c:
            total=c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]+c.execute("SELECT COUNT(*) FROM task_archive").fetchone()[0]; doing=c.execute("SELECT COUNT(*) FROM tasks WHERE status='В работе'").fetchone()[0]
            done=c.execute("SELECT COUNT(*) FROM tasks WHERE status='Выполнено'").fetchone()[0]+c.execute("SELECT COUNT(*) FROM task_archive").fetchone()[0]
            late=c.execute("SELECT COUNT(*) FROM tasks WHERE status!='Выполнено' AND due_date < ?",(date.today().isoformat(),)).fetchone()[0]
        for lab,val in zip(self.metrics,[total,doing,done,late]): lab.setText(str(val))

    def refresh_tasks(self):
        if not hasattr(self,"tasks_list"): return
        self.tasks_list.clear(); filt=self.task_filter.currentText()
        with db() as c:
            sql="SELECT t.*,p.name AS project FROM tasks t LEFT JOIN projects p ON p.id=t.project_id"; args=()
            if filt!="Все задачи": sql+=" WHERE t.status=?"; args=(filt,)
            sql+=" ORDER BY CASE priority WHEN 'Высокий' THEN 0 WHEN 'Средний' THEN 1 ELSE 2 END, due_date"
            rows=c.execute(sql,args).fetchall()
        for r in rows:
            txt=f"{r['title']}   •   {r['status']}   •   {r['priority']}   •   {r['due_date'] or 'Без срока'}"; txt+=f"   •   {r['project']}" if r["project"] else ""
            it=QListWidgetItem(txt); it.setData(Qt.UserRole,r["id"]); self.tasks_list.addItem(it)

    def refresh_projects(self):
        if not hasattr(self,"projects_list"): return
        self.projects_list.clear()
        with db() as c: rows=c.execute("SELECT p.*,COUNT(CASE WHEN t.status!='Выполнено' THEN 1 END) active,COUNT(CASE WHEN t.status='Выполнено' THEN 1 END) done,COUNT(t.id) total FROM projects p LEFT JOIN tasks t ON t.project_id=p.id GROUP BY p.id ORDER BY p.name").fetchall()
        for r in rows:
            it=QListWidgetItem(f"◇  {r['name']}     ·     {r['total']} задач  ·  {r['done']} выполнено\n    {r['description']}"); it.setData(Qt.UserRole,r["id"]); self.projects_list.addItem(it)

    def refresh_kanban(self):
        if not hasattr(self,"kanban_lists"): return
        for lst in self.kanban_lists: lst.clear()
        with db() as c: rows=c.execute("SELECT id,title,status,priority,due_date FROM tasks WHERE status IN ('К выполнению','В работе','Выполнено') ORDER BY due_date").fetchall()
        for r in rows:
            ix=STATUSES.index(r["status"]); it=QListWidgetItem(f"{r['title']}\n{r['priority']} • {r['due_date'] or 'Без срока'}"); it.setData(Qt.UserRole,r["id"]); self.kanban_lists[ix].addItem(it)

    def refresh_upcoming(self):
        if not hasattr(self,"upcoming"): return
        self.upcoming.clear()
        with db() as c: rows=c.execute("SELECT title,due_date FROM tasks WHERE status!='Выполнено' AND due_date IS NOT NULL ORDER BY due_date LIMIT 6").fetchall()
        for r in rows: self.upcoming.addItem(f"{r['due_date']}   {r['title']}")

    def add_task(self,project_id=None):
        dlg=TaskDialog(self,project_id=project_id)
        if dlg.exec():
            vals=dlg.values()
            if not vals[0]: QMessageBox.warning(self,"Проверка","Введите название задачи."); return
            with db() as c: c.execute("INSERT INTO tasks(title,description,project_id,status,priority,due_date) VALUES(?,?,?,?,?,?)",vals)
            self.refresh_all()

    def selected_task_id(self):
        item=self.tasks_list.currentItem() if hasattr(self,"tasks_list") else None
        return item.data(Qt.UserRole) if item else None

    def edit_task_by_id(self,tid):
        if not tid:return
        with db() as c: task=c.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone()
        if not task:return
        dlg=TaskDialog(self,task)
        if dlg.exec():
            vals=dlg.values()
            if not vals[0]: QMessageBox.warning(self,"Проверка","Введите название задачи."); return
            with db() as c:c.execute("UPDATE tasks SET title=?,description=?,project_id=?,status=?,priority=?,due_date=? WHERE id=?",(*vals,tid))
            self.refresh_all()

    def edit_selected_task(self): self.edit_task_by_id(self.selected_task_id())

    def delete_selected_task(self):
        tid=self.selected_task_id()
        if tid and QMessageBox.question(self,"Удаление","Удалить выбранную задачу безвозвратно?")==QMessageBox.Yes:
            with db() as c:c.execute("DELETE FROM tasks WHERE id=?",(tid,))
            self.refresh_all()

    def add_project(self):
        dlg=ProjectDialog(self)
        if dlg.exec():
            if not dlg.name.text().strip(): QMessageBox.warning(self,"Проверка","Введите название проекта."); return
            with db() as c:c.execute("INSERT INTO projects(name,description) VALUES(?,?)",(dlg.name.text().strip(),dlg.desc.text().strip()))
            self.refresh_all()

    def open_project(self,item):
        pid=item.data(Qt.UserRole)
        with db() as c:
            p=c.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone()
            tasks=c.execute("SELECT * FROM tasks WHERE project_id=? ORDER BY due_date",(pid,)).fetchall()
            archived=c.execute("SELECT * FROM task_archive WHERE project_name=? ORDER BY completed_at DESC",(p["name"],)).fetchall() if p else []
        if not p:return
        dlg=QDialog(self); dlg.setWindowTitle(f"Проект — {p['name']}"); dlg.resize(720,560); lay=QVBoxLayout(dlg)
        head=QLabel(p["name"]); head.setObjectName("PageTitle"); lay.addWidget(head)
        desc=QLabel(p["description"] or "Описание не добавлено"); desc.setObjectName("Muted"); lay.addWidget(desc)
        done=sum(1 for t in tasks if t["status"]=="Выполнено")+len(archived); total=len(tasks)+len(archived)
        progress=QLabel(f"Прогресс: {done} из {total} задач завершено"); lay.addWidget(progress)
        lst=QListWidget()
        for t in tasks:
            it=QListWidgetItem(f"{t['title']}  •  {t['status']}  •  {t['priority']}  •  {t['due_date'] or 'Без срока'}"); it.setData(Qt.UserRole,t["id"]); lst.addItem(it)
        for t in archived: lst.addItem(f"✓ {t['title']}  •  В архиве завершённых")
        lay.addWidget(lst)
        row=QHBoxLayout(); add=QPushButton("+ Добавить задачу"); add.setObjectName("Primary"); edit=QPushButton("Изменить выбранную"); close=QPushButton("Закрыть")
        row.addWidget(add); row.addWidget(edit); row.addStretch(); row.addWidget(close); lay.addLayout(row)
        add.clicked.connect(lambda:self.add_task_from_project(pid,dlg)); edit.clicked.connect(lambda:self.edit_project_task(lst,dlg)); close.clicked.connect(dlg.accept)
        dlg.exec()

    def add_task_from_project(self,pid,dlg):
        self.add_task(pid); dlg.accept()

    def edit_project_task(self,lst,dlg):
        it=lst.currentItem()
        if it and it.data(Qt.UserRole): self.edit_task_by_id(it.data(Qt.UserRole)); dlg.accept()

    def kanban_change(self,item,current):
        tid=item.data(Qt.UserRole)
        if current=="Выполнено":
            with db() as c:
                row=c.execute("SELECT t.*,p.name project_name FROM tasks t LEFT JOIN projects p ON p.id=t.project_id WHERE t.id=?",(tid,)).fetchone()
                if row:
                    c.execute("INSERT OR IGNORE INTO task_archive(task_id,title,description,project_name,priority,due_date,completed_at) VALUES(?,?,?,?,?,?,?)",(row["id"],row["title"],row["description"],row["project_name"],row["priority"],row["due_date"],datetime.now().isoformat(timespec="seconds")))
                    c.execute("DELETE FROM tasks WHERE id=?",(tid,))
        else:
            nxt={"К выполнению":"В работе","В работе":"Выполнено"}[current]
            with db() as c:c.execute("UPDATE tasks SET status=? WHERE id=?",(nxt,tid))
        self.refresh_all()

    def mark_calendar_dates(self):
        if not hasattr(self,"calendar"):return
        self.calendar.setDateTextFormat(QDate(),QTextCharFormat())
        with db() as c: rows=c.execute("SELECT due_date,status FROM tasks WHERE due_date BETWEEN ? AND ?",(date.today().isoformat(),(date.today()+timedelta(days=365)).isoformat())).fetchall()
        for r in rows:
            if not r["due_date"]:continue
            d=date.fromisoformat(r["due_date"]); q=QDate(d.year,d.month,d.day); fmt=QTextCharFormat()
            fmt.setFontWeight(QFont.Bold); fmt.setForeground(QColor("#aebaff" if r["status"]!="Выполнено" else "#78d6a3")); fmt.setBackground(QColor("#303958" if r["status"]!="Выполнено" else "#244436")); self.calendar.setDateTextFormat(q,fmt)

    def refresh_calendar_tasks(self):
        if not hasattr(self,"calendar_tasks"):return
        q=self.calendar.selectedDate(); self.calendar_day_title.setText("Задачи на "+q.toString("dd.MM.yyyy")); self.calendar_tasks.clear(); key=q.toString("yyyy-MM-dd")
        with db() as c:rows=c.execute("SELECT id,title,status,priority FROM tasks WHERE due_date=? ORDER BY status,title",(key,)).fetchall()
        if not rows:self.calendar_tasks.addItem("На эту дату задач нет.")
        for r in rows:
            it=QListWidgetItem(f"{r['title']}  •  {r['status']}  •  {r['priority']}"); it.setData(Qt.UserRole,r["id"]); self.calendar_tasks.addItem(it)

    def add_task_for_calendar_date(self):
        q=self.calendar.selectedDate(); dlg=TaskDialog(self); dlg.due.setDate(q)
        if dlg.exec():
            vals=dlg.values()
            if not vals[0]:QMessageBox.warning(self,"Проверка","Введите название задачи.");return
            with db() as c:c.execute("INSERT INTO tasks(title,description,project_id,status,priority,due_date) VALUES(?,?,?,?,?,?)",vals)
            self.refresh_all()

    def open_calendar_task(self,item):
        tid=item.data(Qt.UserRole)
        if tid:self.edit_task_by_id(tid)

    @staticmethod
    def ics_escape(value):
        return str(value or "").replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\n','\\n')

    def export_calendar(self):
        with db() as c:rows=c.execute("SELECT t.*,p.name project FROM tasks t LEFT JOIN projects p ON p.id=t.project_id WHERE due_date IS NOT NULL ORDER BY due_date").fetchall()
        lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//LifeFlow//Personal Planner//RU","CALSCALE:GREGORIAN","METHOD:PUBLISH"]
        for r in rows:
            try:d=datetime.strptime(r["due_date"],"%Y-%m-%d").date()
            except (ValueError,TypeError):continue
            lines += ["BEGIN:VEVENT",f"UID:lifeflow-task-{r['id']}@lifeflow.local",f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}",f"DTEND;VALUE=DATE:{(d+timedelta(days=1)).strftime('%Y%m%d')}",f"SUMMARY:{self.ics_escape(r['title'])}",f"DESCRIPTION:{self.ics_escape(r['description'])}\\nСтатус: {self.ics_escape(r['status'])}\\nПриоритет: {self.ics_escape(r['priority'])}","END:VEVENT"]
        lines.append("END:VCALENDAR")
        path=BASE_DIR/"LifeFlow_calendar.ics"; path.write_text("\r\n".join(lines)+"\r\n",encoding="utf-8")
        QMessageBox.information(self,"Календарь экспортирован",f"Создан файл:\n{path}\n\nОткройте его, чтобы импортировать события в приложение календаря Windows/Outlook. Экспорт односторонний: изменения в Windows-календаре не возвращаются автоматически в LifeFlow.")
        try:
            if os.name=="nt":os.startfile(str(path))
        except OSError:pass

if __name__=="__main__":
    app=QApplication(sys.argv); app.setStyle("Fusion"); app.setFont(QFont("Segoe UI",10)); app.setStyleSheet(STYLE)
    init_db(); win=LifeFlow(); win.show(); sys.exit(app.exec())
