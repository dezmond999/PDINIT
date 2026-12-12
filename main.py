
import sys, sqlite3
from datetime import date, timedelta
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget, QLineEdit, QTextEdit, QComboBox,
    QDateEdit, QDialog, QFormLayout, QMessageBox, QScrollArea, QGridLayout,
    QListWidget, QListWidgetItem, QSplitter
)

DB = "lifeflow.db"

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
QScrollArea { border:0; background:transparent; }
"""

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS projects(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            description TEXT DEFAULT '', color TEXT DEFAULT '#6878e8')""")
        c.execute("""CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            description TEXT DEFAULT '', project_id INTEGER,
            status TEXT DEFAULT 'К выполнению', priority TEXT DEFAULT 'Средний',
            due_date TEXT, created_at TEXT DEFAULT CURRENT_DATE,
            FOREIGN KEY(project_id) REFERENCES projects(id))""")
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

class Panel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent); self.setObjectName("Panel")

class TaskDialog(QDialog):
    def __init__(self, parent=None, task=None):
        super().__init__(parent); self.task = task
        self.setWindowTitle("Задача" if task else "Новая задача")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self); form = QFormLayout()
        self.title = QLineEdit(task["title"] if task else "")
        self.desc = QTextEdit(); self.desc.setFixedHeight(75)
        if task: self.desc.setPlainText(task["description"] or "")
        self.project = QComboBox()
        with db() as c:
            projects = c.execute("SELECT id,name FROM projects ORDER BY name").fetchall()
        self.project.addItem("Без проекта", None)
        for p in projects: self.project.addItem(p["name"], p["id"])
        if task:
            idx = self.project.findData(task["project_id"])
            if idx >= 0: self.project.setCurrentIndex(idx)
        self.status = QComboBox(); self.status.addItems(["К выполнению","В работе","Выполнено"])
        self.priority = QComboBox(); self.priority.addItems(["Низкий","Средний","Высокий"])
        self.due = QDateEdit(); self.due.setCalendarPopup(True); self.due.setDisplayFormat("dd.MM.yyyy")
        self.due.setDate(date.fromisoformat(task["due_date"]) if task and task["due_date"] else date.today())
        if task:
            self.status.setCurrentText(task["status"]); self.priority.setCurrentText(task["priority"])
        form.addRow("Название", self.title); form.addRow("Описание", self.desc)
        form.addRow("Проект", self.project); form.addRow("Статус", self.status)
        form.addRow("Приоритет", self.priority); form.addRow("Срок", self.due)
        lay.addLayout(form)
        row = QHBoxLayout(); save = QPushButton("Сохранить"); save.setObjectName("Primary")
        cancel = QPushButton("Отмена"); row.addStretch(); row.addWidget(cancel); row.addWidget(save); lay.addLayout(row)
        save.clicked.connect(self.accept); cancel.clicked.connect(self.reject)

    def values(self):
        return (self.title.text().strip(), self.desc.toPlainText().strip(),
                self.project.currentData(), self.status.currentText(),
                self.priority.currentText(), self.due.date().toString("yyyy-MM-dd"))

class LifeFlow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("LifeFlow — персональный Agile-планировщик")
        self.resize(1240, 790); self.setMinimumSize(980, 650)
        root = QWidget(); self.setCentralWidget(root); outer = QHBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        side = QFrame(); side.setObjectName("Sidebar"); side.setFixedWidth(220); sl = QVBoxLayout(side); sl.setContentsMargins(16,20,16,16)
        brand = QLabel("◈ LifeFlow"); brand.setObjectName("Brand"); sl.addWidget(brand)
        sl.addWidget(QLabel("WORKSPACE"))
        self.stack = QStackedWidget()
        self.nav_buttons = []
        pages = ["Обзор","Проекты","Задачи","Kanban","Спринты","Календарь","Аналитика","Настройки"]
        for i, name in enumerate(pages):
            b = QPushButton(("▦  " if i==0 else "◇  ")+name); b.setObjectName("Nav"); b.setCheckable(True)
            b.clicked.connect(lambda checked=False, ix=i: self.navigate(ix))
            sl.addWidget(b); self.nav_buttons.append(b)
        sl.addStretch(); sl.addWidget(QLabel("PERSONAL WORKSPACE")); sl.addWidget(QLabel("Локальный режим • SQLite", objectName="Muted"))
        outer.addWidget(side)
        content = QWidget(); cl = QVBoxLayout(content); cl.setContentsMargins(28,24,28,24); cl.setSpacing(18)
        top = QHBoxLayout(); self.heading = QLabel("Обзор"); self.heading.setObjectName("PageTitle")
        top.addWidget(self.heading); top.addStretch()
        add = QPushButton("+ Новая задача"); add.setObjectName("Primary"); add.clicked.connect(self.add_task); top.addWidget(add)
        cl.addLayout(top); self.stack.addWidget(self.dashboard_page())
        self.stack.addWidget(self.projects_page()); self.stack.addWidget(self.tasks_page())
        self.stack.addWidget(self.kanban_page())
        for name, desc in [("Спринты","Планирование недельных циклов будет расширено в следующей версии."),
                           ("Календарь","Здесь появится календарное представление задач."),
                           ("Аналитика","Здесь будут собраны графики и показатели продуктивности."),
                           ("Настройки","Персонализация интерфейса и параметры приложения.")]:
            self.stack.addWidget(self.placeholder_page(name, desc))
        cl.addWidget(self.stack); outer.addWidget(content,1)
        self.nav_buttons[0].setChecked(True); self.refresh_all()

    def page_header(self, title, subtitle=""):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0)
        t=QLabel(title); t.setObjectName("PageTitle"); l.addWidget(t)
        if subtitle: s=QLabel(subtitle); s.setObjectName("Muted"); l.addWidget(s)
        return w

    def dashboard_page(self):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); l.setSpacing(18)
        l.addWidget(QLabel("Ваш личный центр управления")); 
        grid=QGridLayout(); grid.setSpacing(14); self.metrics=[]
        for i,(cap,accent) in enumerate([("Всего задач",""),("В работе",""),("Выполнено",""),("Просрочено","")]):
            p=Panel(); pl=QVBoxLayout(p); val=QLabel("0"); val.setObjectName("Metric"); c=QLabel(cap); c.setObjectName("MetricCaption")
            pl.addWidget(val); pl.addWidget(c); grid.addWidget(p,0,i); self.metrics.append(val)
        l.addLayout(grid)
        row=QHBoxLayout()
        p=Panel(); pp=QVBoxLayout(p); pp.addWidget(QLabel("Ближайшие задачи")); self.upcoming=QListWidget(); pp.addWidget(self.upcoming); row.addWidget(p,2)
        p2=Panel(); p2l=QVBoxLayout(p2); p2l.addWidget(QLabel("Фокус LifeFlow"))
        p2l.addWidget(QLabel("Планируйте небольшими шагами.\n\nРазбивайте большие цели на проекты,\nа проекты — на конкретные задачи.\n\nИспользуйте Kanban, чтобы видеть\nтекущий прогресс.",objectName="Muted")); row.addWidget(p2,1)
        l.addLayout(row); return w

    def projects_page(self):
        w=QWidget(); l=QVBoxLayout(w); bar=QHBoxLayout(); bar.addWidget(self.page_header("Проекты","Группируйте задачи по направлениям жизни.")); bar.addStretch()
        b=QPushButton("+ Добавить проект"); b.setObjectName("Primary"); b.clicked.connect(self.add_project); bar.addWidget(b); l.addLayout(bar)
        self.projects_list=QListWidget(); l.addWidget(self.projects_list); return w

    def tasks_page(self):
        w=QWidget(); l=QVBoxLayout(w); l.addWidget(self.page_header("Все задачи","Создавайте задачи, назначайте приоритеты и сроки."))
        bar=QHBoxLayout(); self.task_filter=QComboBox(); self.task_filter.addItems(["Все задачи","К выполнению","В работе","Выполнено"])
        self.task_filter.currentTextChanged.connect(self.refresh_tasks); bar.addWidget(self.task_filter); bar.addStretch()
        edit=QPushButton("Изменить"); edit.clicked.connect(self.edit_selected_task); delete=QPushButton("Удалить"); delete.clicked.connect(self.delete_selected_task)
        bar.addWidget(edit); bar.addWidget(delete); l.addLayout(bar)
        self.tasks_list=QListWidget(); self.tasks_list.itemDoubleClicked.connect(lambda _: self.edit_selected_task()); l.addWidget(self.tasks_list); return w

    def kanban_page(self):
        w=QWidget(); l=QVBoxLayout(w); l.addWidget(self.page_header("Kanban-доска","Перемещайте задачи по этапам рабочего процесса."))
        row=QHBoxLayout(); self.kanban_lists=[]
        for status in ["К выполнению","В работе","Выполнено"]:
            p=Panel(); pl=QVBoxLayout(p); h=QLabel(status); h.setStyleSheet("font-weight:700;font-size:16px"); pl.addWidget(h)
            lst=QListWidget(); lst.itemDoubleClicked.connect(lambda item, s=status: self.kanban_change(item,s)); pl.addWidget(lst)
            self.kanban_lists.append(lst); row.addWidget(p)
        l.addLayout(row); hint=QLabel("Дважды щёлкните задачу, чтобы перенести её на следующий этап."); hint.setObjectName("Muted"); l.addWidget(hint); return w

    def placeholder_page(self, title, desc):
        w=QWidget(); l=QVBoxLayout(w); l.addWidget(self.page_header(title,desc))
        p=Panel(); pl=QVBoxLayout(p); pl.addStretch()
        icon=QLabel("✦"); icon.setAlignment(Qt.AlignCenter); icon.setStyleSheet("font-size:42px;color:#8795ff")
        msg=QLabel("Раздел подготовлен для дальнейшего развития"); msg.setAlignment(Qt.AlignCenter); msg.setStyleSheet("font-size:19px;font-weight:700")
        sub=QLabel("В первой версии здесь доступен демонстрационный экран."); sub.setObjectName("Muted"); sub.setAlignment(Qt.AlignCenter)
        pl.addWidget(icon); pl.addWidget(msg); pl.addWidget(sub); pl.addStretch(); l.addWidget(p,1); return w

    def navigate(self, ix):
        self.stack.setCurrentIndex(ix); self.heading.setText(["Обзор","Проекты","Задачи","Kanban","Спринты","Календарь","Аналитика","Настройки"][ix])
        for i,b in enumerate(self.nav_buttons): b.setChecked(i==ix)
        self.refresh_all()

    def refresh_all(self):
        self.refresh_metrics(); self.refresh_tasks(); self.refresh_projects(); self.refresh_kanban(); self.refresh_upcoming()

    def refresh_metrics(self):
        with db() as c:
            total=c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
            doing=c.execute("SELECT COUNT(*) FROM tasks WHERE status='В работе'").fetchone()[0]
            done=c.execute("SELECT COUNT(*) FROM tasks WHERE status='Выполнено'").fetchone()[0]
            late=c.execute("SELECT COUNT(*) FROM tasks WHERE status!='Выполнено' AND due_date < ?",(date.today().isoformat(),)).fetchone()[0]
        for lab,val in zip(self.metrics,[total,doing,done,late]): lab.setText(str(val))

    def refresh_tasks(self):
        if not hasattr(self,"tasks_list"): return
        self.tasks_list.clear(); filt=self.task_filter.currentText() if hasattr(self,"task_filter") else "Все задачи"
        with db() as c:
            sql="SELECT t.*,p.name AS project FROM tasks t LEFT JOIN projects p ON p.id=t.project_id"
            args=()
            if filt!="Все задачи": sql+=" WHERE t.status=?"; args=(filt,)
            sql+=" ORDER BY CASE priority WHEN 'Высокий' THEN 0 WHEN 'Средний' THEN 1 ELSE 2 END, due_date"
            rows=c.execute(sql,args).fetchall()
        for r in rows:
            text=f"{r['title']}   •   {r['status']}   •   {r['priority']}   •   {r['due_date'] or 'Без срока'}"
            if r["project"]: text += f"   •   {r['project']}"
            item=QListWidgetItem(text); item.setData(Qt.UserRole,r["id"]); self.tasks_list.addItem(item)

    def refresh_projects(self):
        if not hasattr(self,"projects_list"): return
        self.projects_list.clear()
        with db() as c: rows=c.execute("SELECT p.*,COUNT(t.id) n FROM projects p LEFT JOIN tasks t ON t.project_id=p.id GROUP BY p.id ORDER BY p.name").fetchall()
        for r in rows: self.projects_list.addItem(f"  ◇  {r['name']}     ·     {r['n']} задач\n      {r['description']}")

    def refresh_kanban(self):
        if not hasattr(self,"kanban_lists"): return
        for lst in self.kanban_lists: lst.clear()
        with db() as c: rows=c.execute("SELECT id,title,status,priority,due_date FROM tasks ORDER BY due_date").fetchall()
        for r in rows:
            ix=["К выполнению","В работе","Выполнено"].index(r["status"])
            item=QListWidgetItem(f"{r['title']}\n{r['priority']} • {r['due_date'] or 'Без срока'}")
            item.setData(Qt.UserRole,r["id"]); self.kanban_lists[ix].addItem(item)

    def refresh_upcoming(self):
        if not hasattr(self,"upcoming"): return
        self.upcoming.clear()
        with db() as c: rows=c.execute("SELECT title,due_date,status FROM tasks WHERE status!='Выполнено' ORDER BY due_date LIMIT 6").fetchall()
        for r in rows: self.upcoming.addItem(f"{r['due_date'] or '—'}   {r['title']}")

    def add_task(self):
        dlg=TaskDialog(self)
        if dlg.exec():
            vals=dlg.values()
            if not vals[0]: QMessageBox.warning(self,"Проверка","Введите название задачи."); return
            with db() as c: c.execute("INSERT INTO tasks(title,description,project_id,status,priority,due_date) VALUES(?,?,?,?,?,?)",vals)
            self.refresh_all()

    def selected_task_id(self):
        item=self.tasks_list.currentItem() if hasattr(self,"tasks_list") else None
        return item.data(Qt.UserRole) if item else None

    def edit_selected_task(self):
        tid=self.selected_task_id()
        if not tid: return
        with db() as c: task=c.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone()
        dlg=TaskDialog(self,task)
        if dlg.exec():
            vals=dlg.values()
            if not vals[0]: QMessageBox.warning(self,"Проверка","Введите название задачи."); return
            with db() as c: c.execute("UPDATE tasks SET title=?,description=?,project_id=?,status=?,priority=?,due_date=? WHERE id=?",(*vals,tid))
            self.refresh_all()

    def delete_selected_task(self):
        tid=self.selected_task_id()
        if not tid: return
        if QMessageBox.question(self,"Удаление","Удалить выбранную задачу?")==QMessageBox.Yes:
            with db() as c: c.execute("DELETE FROM tasks WHERE id=?",(tid,))
            self.refresh_all()

    def add_project(self):
        dlg=QDialog(self); dlg.setWindowTitle("Новый проект"); form=QFormLayout(dlg)
        name=QLineEdit(); desc=QLineEdit(); form.addRow("Название",name); form.addRow("Описание",desc)
        row=QHBoxLayout(); save=QPushButton("Создать"); save.setObjectName("Primary"); cancel=QPushButton("Отмена")
        row.addWidget(cancel); row.addWidget(save); form.addRow(row)
        save.clicked.connect(dlg.accept); cancel.clicked.connect(dlg.reject)
        if dlg.exec():
            if not name.text().strip(): QMessageBox.warning(self,"Проверка","Введите название проекта."); return
            with db() as c: c.execute("INSERT INTO projects(name,description) VALUES(?,?)",(name.text().strip(),desc.text().strip()))
            self.refresh_all()

    def kanban_change(self,item,current):
        tid=item.data(Qt.UserRole); nxt={"К выполнению":"В работе","В работе":"Выполнено","Выполнено":"К выполнению"}[current]
        with db() as c: c.execute("UPDATE tasks SET status=? WHERE id=?",(nxt,tid))
        self.refresh_all()

if __name__ == "__main__":
    app=QApplication(sys.argv); app.setStyle("Fusion"); app.setFont(QFont("Segoe UI",10)); app.setStyleSheet(STYLE)
    init_db(); win=LifeFlow(); win.show(); sys.exit(app.exec())
