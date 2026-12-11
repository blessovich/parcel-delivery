import csv
import json
import os
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime, timedelta, date

APP_TITLE = "Система доставки посылок"
DATA_FILE = "parcels.json"
BACKUP_DIR = "backups"

DELIVERY_METHODS = {
    "Стандартная": (1.0, 5),
    "Ускоренная": (1.5, 3),
    "Курьерская": (1.8, 2),
    "Экспресс": (2.2, 1),
}
RECEIVE_METHODS = ["Курьером", "В пункте выдачи", "В почтовом отделении"]
CATEGORIES = ["Документы", "Одежда", "Техника", "Продукты", "Хрупкий груз", "Другое"]
STATUSES = [
    "Зарегистрирована", "Принята на складе", "Отправлена", "В пути",
    "Прибыла", "Передана курьеру", "Готова к выдаче", "Доставлена",
    "Возвращена", "Отменена"
]
BASE_RATE = 500          # базовый тариф за 1 кг
COURIER_FEE = 700        # надбавка за курьерскую доставку
FRAGILE_FEE = 500        # надбавка за хрупкий груз


def now_text():
    return datetime.now().strftime("%d.%m.%Y %H:%M:%S")


class ParcelApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1200x800")
        self.root.minsize(1000, 700)
        self.parcels = []
        self.next_number = 1
        self.load_data()
        self.build_ui()
        self.refresh_table()
        self.refresh_statistics()

    def build_ui(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.register_tab = ttk.Frame(self.notebook)
        self.list_tab = ttk.Frame(self.notebook)
        self.status_tab = ttk.Frame(self.notebook)
        self.track_tab = ttk.Frame(self.notebook)
        self.report_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.register_tab, text="Регистрация посылки")
        self.notebook.add(self.list_tab, text="Список отправлений")
        self.notebook.add(self.status_tab, text="Изменение статуса")
        self.notebook.add(self.track_tab, text="Отслеживание")
        self.notebook.add(self.report_tab, text="Отчёты")

        self.build_register_tab()
        self.build_list_tab()
        self.build_status_tab()
        self.build_track_tab()
        self.build_report_tab()

    def labeled_entry(self, parent, label, row, column, width=27):
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=5, pady=4)
        entry = ttk.Entry(parent, width=width)
        entry.grid(row=row, column=column + 1, sticky="ew", padx=5, pady=4)
        return entry

    def build_register_tab(self):
        outer = ttk.Frame(self.register_tab, padding=10)
        outer.pack(fill="both", expand=True)

        sender = ttk.LabelFrame(outer, text="Данные отправителя", padding=8)
        sender.pack(fill="x", pady=5)
        receiver = ttk.LabelFrame(outer, text="Данные получателя", padding=8)
        receiver.pack(fill="x", pady=5)
        parcel = ttk.LabelFrame(outer, text="Сведения о посылке", padding=8)
        parcel.pack(fill="x", pady=5)

        self.sender_fields = {}
        self.receiver_fields = {}
        fields = ["Ф.И.О.", "Телефон", "Город", "Адрес", "Email"]
        for i, field in enumerate(fields):
            self.sender_fields[field] = self.labeled_entry(sender, field, i // 3, (i % 3) * 2)
            self.receiver_fields[field] = self.labeled_entry(receiver, field, i // 3, (i % 3) * 2)

        self.parcel_name = self.labeled_entry(parcel, "Наименование", 0, 0)
        ttk.Label(parcel, text="Категория").grid(row=0, column=2, sticky="w", padx=5, pady=4)
        self.category = ttk.Combobox(parcel, values=CATEGORIES, state="readonly", width=24)
        self.category.grid(row=0, column=3, padx=5, pady=4, sticky="ew")
        self.category.set("Другое")

        self.weight = self.labeled_entry(parcel, "Вес (кг)", 1, 0)
        self.length = self.labeled_entry(parcel, "Длина (см)", 1, 2)
        self.width = self.labeled_entry(parcel, "Ширина (см)", 2, 0)
        self.height = self.labeled_entry(parcel, "Высота (см)", 2, 2)
        self.declared_value = self.labeled_entry(parcel, "Объявленная стоимость (₸)", 3, 0)

        ttk.Label(parcel, text="Способ доставки").grid(row=3, column=2, sticky="w", padx=5, pady=4)
        self.delivery = ttk.Combobox(parcel, values=list(DELIVERY_METHODS), state="readonly", width=24)
        self.delivery.grid(row=3, column=3, padx=5, pady=4, sticky="ew")
        self.delivery.set("Стандартная")

        ttk.Label(parcel, text="Способ получения").grid(row=4, column=0, sticky="w", padx=5, pady=4)
        self.receive = ttk.Combobox(parcel, values=RECEIVE_METHODS, state="readonly", width=24)
        self.receive.grid(row=4, column=1, padx=5, pady=4, sticky="ew")
        self.receive.set(RECEIVE_METHODS[1])

        ttk.Label(parcel, text="Описание содержимого").grid(row=4, column=2, sticky="w", padx=5, pady=4)
        self.description = ttk.Entry(parcel, width=27)
        self.description.grid(row=4, column=3, padx=5, pady=4, sticky="ew")

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=8)
        ttk.Button(actions, text="Рассчитать стоимость", command=self.calculate_price).pack(side="left", padx=5)
        ttk.Button(actions, text="Зарегистрировать посылку", command=self.register_parcel).pack(side="left", padx=5)
        self.price_result = ttk.Label(actions, text="Стоимость и срок доставки не рассчитаны.")
        self.price_result.pack(side="left", padx=15)

    def build_list_tab(self):
        top = ttk.Frame(self.list_tab, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Поиск (трек-номер, Ф.И.О., телефон):").pack(side="left")
        self.list_search = ttk.Entry(top, width=28)
        self.list_search.pack(side="left", padx=5)
        ttk.Button(top, text="Найти", command=self.refresh_table).pack(side="left")
        ttk.Button(top, text="Сбросить", command=self.clear_list_filters).pack(side="left", padx=4)

        filters = ttk.Frame(self.list_tab, padding=(8, 0))
        filters.pack(fill="x")
        ttk.Label(filters, text="Статус:").pack(side="left")
        self.filter_status = ttk.Combobox(filters, values=["Все"] + STATUSES, state="readonly", width=20)
        self.filter_status.set("Все")
        self.filter_status.pack(side="left", padx=4)
        ttk.Label(filters, text="Город:").pack(side="left")
        self.filter_city = ttk.Entry(filters, width=18)
        self.filter_city.pack(side="left", padx=4)
        ttk.Label(filters, text="Доставка:").pack(side="left")
        self.filter_delivery = ttk.Combobox(filters, values=["Все"] + list(DELIVERY_METHODS), state="readonly", width=16)
        self.filter_delivery.set("Все")
        self.filter_delivery.pack(side="left", padx=4)
        ttk.Button(filters, text="Применить фильтры", command=self.refresh_table).pack(side="left", padx=4)

        columns = ("track", "sender", "receiver", "city", "weight", "method", "price", "date", "status")
        self.tree = ttk.Treeview(self.list_tab, columns=columns, show="headings", height=20)
        headings = {
            "track": "Трек-номер", "sender": "Отправитель", "receiver": "Получатель",
            "city": "Город назначения", "weight": "Вес, кг", "method": "Доставка",
            "price": "Стоимость, ₸", "date": "Дата", "status": "Статус"
        }
        widths = {"track": 115, "sender": 140, "receiver": 140, "city": 110, "weight": 65,
                  "method": 100, "price": 100, "date": 135, "status": 145}
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], anchor="center")
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)

        bottom = ttk.Frame(self.list_tab, padding=8)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Сортировать по дате", command=lambda: self.sort_parcels("date")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Сортировать по стоимости", command=lambda: self.sort_parcels("price")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Сортировать по весу", command=lambda: self.sort_parcels("weight")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Редактировать", command=self.edit_selected).pack(side="left", padx=3)
        ttk.Button(bottom, text="Отменить отправление", command=self.cancel_selected).pack(side="left", padx=3)
        ttk.Button(bottom, text="Удалить", command=self.delete_selected).pack(side="left", padx=3)
        ttk.Button(bottom, text="История статусов", command=self.show_history).pack(side="left", padx=3)

    def build_status_tab(self):
        frame = ttk.Frame(self.status_tab, padding=20)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Выберите посылку в списке отправлений, затем укажите новый статус.",
                  font=("Arial", 12)).pack(anchor="w", pady=10)
        ttk.Label(frame, text="Трек-номер:").pack(anchor="w")
        self.status_track = ttk.Entry(frame, width=30)
        self.status_track.pack(anchor="w", pady=5)
        ttk.Label(frame, text="Новый статус:").pack(anchor="w")
        self.new_status = ttk.Combobox(frame, values=STATUSES, state="readonly", width=28)
        self.new_status.pack(anchor="w", pady=5)
        self.new_status.set(STATUSES[1])
        ttk.Button(frame, text="Изменить статус", command=self.change_status).pack(anchor="w", pady=10)

    def build_track_tab(self):
        frame = ttk.Frame(self.track_tab, padding=15)
        frame.pack(fill="both", expand=True)
        search = ttk.Frame(frame)
        search.pack(fill="x")
        ttk.Label(search, text="Введите трек-номер:").pack(side="left")
        self.track_entry = ttk.Entry(search, width=30)
        self.track_entry.pack(side="left", padx=5)
        ttk.Button(search, text="Отследить", command=self.track_parcel).pack(side="left")
        self.track_result = tk.Text(frame, height=25, wrap="word")
        self.track_result.pack(fill="both", expand=True, pady=10)

    def build_report_tab(self):
        frame = ttk.Frame(self.report_tab, padding=15)
        frame.pack(fill="both", expand=True)
        period = ttk.Frame(frame)
        period.pack(fill="x", pady=5)
        ttk.Label(period, text="Начальная дата (ДД.ММ.ГГГГ):").pack(side="left")
        self.date_from = ttk.Entry(period, width=14)
        self.date_from.pack(side="left", padx=5)
        ttk.Label(period, text="Конечная дата:").pack(side="left")
        self.date_to = ttk.Entry(period, width=14)
        self.date_to.pack(side="left", padx=5)
        ttk.Button(period, text="Сформировать отчёт", command=self.make_report).pack(side="left", padx=5)
        ttk.Button(period, text="Экспорт CSV", command=self.export_csv).pack(side="left", padx=5)
        ttk.Button(period, text="Резервная копия", command=self.backup_data).pack(side="left", padx=5)
        self.report_text = tk.Text(frame, height=24, wrap="word")
        self.report_text.pack(fill="both", expand=True, pady=8)

    def get_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Выбор", "Сначала выберите посылку в таблице.")
            return None
        track = self.tree.item(selection[0], "values")[0]
        return self.find_parcel(track)

    def find_parcel(self, track):
        return next((p for p in self.parcels if p["track"] == track), None)

    def validate_person(self, data, title):
        required = ["Ф.И.О.", "Телефон", "Город", "Адрес", "Email"]
        if any(not data.get(k, "").strip() for k in required):
            raise ValueError(f"Заполните все обязательные поля: {title}.")
        phone = data["Телефон"].replace("+", "").replace("-", "").replace(" ", "").replace("(", "").replace(")", "")
        if not phone.isdigit() or len(phone) < 10:
            raise ValueError(f"Неверный номер телефона ({title}).")
        email = data["Email"].strip()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError(f"Неверный адрес электронной почты ({title}).")

    def numeric(self, entry, label, allow_zero=False):
        try:
            value = float(entry.get().replace(",", "."))
        except ValueError:
            raise ValueError(f"Поле «{label}» должно содержать число.")
        if value < 0 or (not allow_zero and value == 0):
            raise ValueError(f"Поле «{label}» должно быть {'неотрицательным' if allow_zero else 'больше нуля'}.")
        return value

    def parcel_values(self):
        sender = {k: v.get().strip() for k, v in self.sender_fields.items()}
        receiver = {k: v.get().strip() for k, v in self.receiver_fields.items()}
        self.validate_person(sender, "отправителя")
        self.validate_person(receiver, "получателя")
        if not self.parcel_name.get().strip():
            raise ValueError("Введите наименование посылки.")
        weight = self.numeric(self.weight, "Вес")
        length = self.numeric(self.length, "Длина")
        width = self.numeric(self.width, "Ширина")
        height = self.numeric(self.height, "Высота")
        declared = self.numeric(self.declared_value, "Объявленная стоимость", allow_zero=True)
        return sender, receiver, weight, length, width, height, declared

    def calculate(self, weight, declared, delivery, category, receive):
        coefficient, days = DELIVERY_METHODS[delivery]
        price = BASE_RATE * weight * coefficient
        if receive == "Курьером":
            price += COURIER_FEE
        if category == "Хрупкий груз":
            price += FRAGILE_FEE
        price += declared * 0.01
        return round(price, 2), days

    def calculate_price(self):
        try:
            _, _, weight, _, _, _, declared = self.parcel_values()
            price, days = self.calculate(weight, declared, self.delivery.get(),
                                         self.category.get(), self.receive.get())
            self.price_result.config(text=f"Стоимость: {price:.2f} ₸ | Срок: около {days} дн.")
        except ValueError as exc:
            messagebox.showerror("Ошибка ввода", str(exc))

    def register_parcel(self):
        try:
            sender, receiver, weight, length, width, height, declared = self.parcel_values()
            delivery = self.delivery.get()
            receive = self.receive.get()
            price, days = self.calculate(weight, declared, delivery, self.category.get(), receive)
            track = f"PKG-{self.next_number:06d}"
            self.next_number += 1
            registered = datetime.now()
            parcel = {
                "track": track, "sender": sender, "receiver": receiver,
                "name": self.parcel_name.get().strip(), "category": self.category.get(),
                "weight": weight, "length": length, "width": width, "height": height,
                "declared_value": declared, "description": self.description.get().strip(),
                "delivery": delivery, "receive": receive, "price": price, "days": days,
                "registered": registered.strftime("%d.%m.%Y %H:%M:%S"),
                "expected": (registered + timedelta(days=days)).strftime("%d.%m.%Y"),
                "status": "Зарегистрирована",
                "history": [{"status": "Зарегистрирована", "date": now_text()}],
                "cancel_reason": ""
            }
            self.parcels.append(parcel)
            self.save_data()
            self.refresh_table()
            self.refresh_statistics()
            self.status_track.delete(0, "end")
            self.status_track.insert(0, track)
            messagebox.showinfo("Успех", f"Посылка зарегистрирована.\nТрек-номер: {track}\nСтоимость: {price:.2f} ₸")
            self.price_result.config(text=f"Зарегистрировано: {track} | {price:.2f} ₸ | около {days} дн.")
        except ValueError as exc:
            messagebox.showerror("Ошибка ввода", str(exc))

    def refresh_table(self):
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        query = self.list_search.get().strip().lower() if hasattr(self, "list_search") else ""
        status = self.filter_status.get() if hasattr(self, "filter_status") else "Все"
        city = self.filter_city.get().strip().lower() if hasattr(self, "filter_city") else ""
        delivery = self.filter_delivery.get() if hasattr(self, "filter_delivery") else "Все"
        for p in self.parcels:
            searchable = " ".join([p["track"], p["sender"]["Ф.И.О."], p["receiver"]["Ф.И.О."],
                                   p["sender"]["Телефон"], p["receiver"]["Телефон"]]).lower()
            if query and query not in searchable:
                continue
            if status != "Все" and p["status"] != status:
                continue
            if city and city not in p["receiver"]["Город"].lower():
                continue
            if delivery != "Все" and p["delivery"] != delivery:
                continue
            self.tree.insert("", "end", values=(
                p["track"], p["sender"]["Ф.И.О."], p["receiver"]["Ф.И.О."],
                p["receiver"]["Город"], p["weight"], p["delivery"], p["price"],
                p["registered"], p["status"]
            ))

    def clear_list_filters(self):
        self.list_search.delete(0, "end")
        self.filter_status.set("Все")
        self.filter_city.delete(0, "end")
        self.filter_delivery.set("Все")
        self.refresh_table()

    def sort_parcels(self, key):
        if key == "date":
            self.parcels.sort(key=lambda p: datetime.strptime(p["registered"], "%d.%m.%Y %H:%M:%S"))
        else:
            self.parcels.sort(key=lambda p: float(p[key]))
        self.refresh_table()

    def change_status(self):
        track = self.status_track.get().strip()
        parcel = self.find_parcel(track)
        if not parcel:
            messagebox.showerror("Ошибка", "Посылка с таким трек-номером не найдена.")
            return
        status = self.new_status.get()
        if not status:
            messagebox.showwarning("Ошибка", "Выберите статус.")
            return
        parcel["status"] = status
        parcel["history"].append({"status": status, "date": now_text()})
        self.save_data()
        self.refresh_table()
        self.refresh_statistics()
        messagebox.showinfo("Готово", f"Статус посылки {track} изменён: {status}")

    def show_history(self):
        parcel = self.get_selected()
        if not parcel:
            return
        win = tk.Toplevel(self.root)
        win.title(f"История перемещения — {parcel['track']}")
        win.geometry("500x400")
        ttk.Label(win, text=f"История статусов: {parcel['track']}", font=("Arial", 12, "bold")).pack(pady=8)
        box = tk.Text(win, wrap="word")
        box.pack(fill="both", expand=True, padx=10, pady=10)
        for item in parcel["history"]:
            box.insert("end", f"{item['date']} — {item['status']}\n")
        box.config(state="disabled")

    def track_parcel(self):
        track = self.track_entry.get().strip()
        parcel = self.find_parcel(track)
        self.track_result.delete("1.0", "end")
        if not parcel:
            self.track_result.insert("end", "Посылка не найдена.")
            return
        lines = [
            f"Трек-номер: {parcel['track']}",
            f"Наименование: {parcel['name']}",
            f"Отправитель: {parcel['sender']['Ф.И.О.']}",
            f"Получатель: {parcel['receiver']['Ф.И.О.']}",
            f"Город назначения: {parcel['receiver']['Город']}",
            f"Вес: {parcel['weight']} кг",
            f"Способ доставки: {parcel['delivery']}",
            f"Способ получения: {parcel['receive']}",
            f"Стоимость: {parcel['price']} ₸",
            f"Текущий статус: {parcel['status']}",
            f"Последнее изменение: {parcel['history'][-1]['date']}",
            f"Предполагаемая дата доставки: {parcel['expected']}",
            "", "История перемещения:"
        ]
        lines += [f"{h['date']} — {h['status']}" for h in parcel["history"]]
        self.track_result.insert("end", "\n".join(lines))

    def edit_selected(self):
        parcel = self.get_selected()
        if not parcel:
            return
        if parcel["status"] in ["Отправлена", "В пути", "Прибыла", "Передана курьеру",
                                "Готова к выдаче", "Доставлена", "Возвращена", "Отменена"]:
            messagebox.showwarning("Запрещено", "Редактирование возможно только до статуса «Отправлена».")
            return
        new_name = simpledialog.askstring("Редактирование", "Новое наименование:", initialvalue=parcel["name"])
        if new_name is None:
            return
        new_description = simpledialog.askstring("Редактирование", "Описание содержимого:",
                                                  initialvalue=parcel["description"])
        if new_description is None:
            return
        parcel["name"] = new_name.strip()
        parcel["description"] = new_description.strip()
        self.save_data()
        self.refresh_table()
        messagebox.showinfo("Готово", "Данные посылки обновлены.")

    def cancel_selected(self):
        parcel = self.get_selected()
        if not parcel:
            return
        if parcel["status"] in ["Доставлена", "Возвращена", "Отменена"]:
            messagebox.showwarning("Невозможно", "Нельзя отменить эту посылку.")
            return
        reason = simpledialog.askstring("Отмена отправления", "Укажите причину отмены:")
        if not reason or not reason.strip():
            messagebox.showwarning("Причина обязательна", "Укажите причину отмены.")
            return
        parcel["cancel_reason"] = reason.strip()
        parcel["status"] = "Отменена"
        parcel["history"].append({"status": "Отменена: " + reason.strip(), "date": now_text()})
        self.save_data()
        self.refresh_table()
        self.refresh_statistics()

    def delete_selected(self):
        parcel = self.get_selected()
        if not parcel:
            return
        if parcel["status"] in ["Отправлена", "В пути", "Прибыла", "Передана курьеру",
                                "Готова к выдаче", "Доставлена"]:
            messagebox.showwarning("Запрещено", "Нельзя удалять отправленные и доставленные посылки.")
            return
        if messagebox.askyesno("Подтверждение", f"Удалить посылку {parcel['track']}?"):
            self.parcels.remove(parcel)
            self.save_data()
            self.refresh_table()
            self.refresh_statistics()

    def refresh_statistics(self):
        if not hasattr(self, "report_text"):
            return
        counts = {status: 0 for status in STATUSES}
        for p in self.parcels:
            counts[p["status"]] = counts.get(p["status"], 0) + 1
        total = sum(float(p["price"]) for p in self.parcels if p["status"] != "Отменена")
        avg_weight = (sum(float(p["weight"]) for p in self.parcels) / len(self.parcels)) if self.parcels else 0
        lines = ["Статистика по статусам:"]
        lines.extend(f"{status}: {count}" for status, count in counts.items())
        lines += ["", f"Общая стоимость зарегистрированных доставок: {total:.2f} ₸",
                  f"Средний вес посылки: {avg_weight:.2f} кг"]
        self.report_text.delete("1.0", "end")
        self.report_text.insert("end", "\n".join(lines))

    def make_report(self):
        try:
            start = datetime.strptime(self.date_from.get().strip(), "%d.%m.%Y").date() if self.date_from.get().strip() else date.min
            end = datetime.strptime(self.date_to.get().strip(), "%d.%m.%Y").date() if self.date_to.get().strip() else date.max
            if start > end:
                raise ValueError("Начальная дата не может быть позже конечной.")
            selected = [p for p in self.parcels
                        if start <= datetime.strptime(p["registered"], "%d.%m.%Y %H:%M:%S").date() <= end]
            delivered = sum(p["status"] == "Доставлена" for p in selected)
            cancelled = sum(p["status"] == "Отменена" for p in selected)
            returned = sum(p["status"] == "Возвращена" for p in selected)
            total = sum(float(p["price"]) for p in selected)
            avg = sum(float(p["weight"]) for p in selected) / len(selected) if selected else 0
            report = [
                f"Отчёт за период: {start.strftime('%d.%m.%Y')} — {end.strftime('%d.%m.%Y')}",
                f"Количество отправлений: {len(selected)}",
                f"Доставлено: {delivered}",
                f"Отменено: {cancelled}",
                f"Возвращено: {returned}",
                f"Общая стоимость: {total:.2f} ₸",
                f"Средний вес: {avg:.2f} кг"
            ]
            self.report_text.delete("1.0", "end")
            self.report_text.insert("end", "\n".join(report))
        except ValueError as exc:
            messagebox.showerror("Ошибка периода", str(exc))

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV файлы", "*.csv")],
                                            title="Сохранить отчёт CSV")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Трек-номер", "Отправитель", "Получатель", "Город", "Вес",
                                 "Доставка", "Стоимость", "Дата", "Статус"])
                for p in self.parcels:
                    writer.writerow([p["track"], p["sender"]["Ф.И.О."], p["receiver"]["Ф.И.О."],
                                     p["receiver"]["Город"], p["weight"], p["delivery"],
                                     p["price"], p["registered"], p["status"]])
            messagebox.showinfo("Экспорт", "Данные успешно сохранены в CSV.")
        except OSError as exc:
            messagebox.showerror("Ошибка файла", str(exc))

    def save_data(self):
        try:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump({"next_number": self.next_number, "parcels": self.parcels},
                          f, ensure_ascii=False, indent=4)
        except (OSError, TypeError) as exc:
            messagebox.showerror("Ошибка сохранения", str(exc))

    def load_data(self):
        if not os.path.exists(DATA_FILE):
            return
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.parcels = data.get("parcels", [])
            self.next_number = data.get("next_number", len(self.parcels) + 1)
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            messagebox.showwarning("Загрузка данных", f"Не удалось загрузить данные: {exc}")

    def backup_data(self):
        try:
            self.save_data()
            os.makedirs(BACKUP_DIR, exist_ok=True)
            if os.path.exists(DATA_FILE):
                filename = "parcels_backup_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
                shutil.copy2(DATA_FILE, os.path.join(BACKUP_DIR, filename))
                messagebox.showinfo("Резервная копия", f"Копия создана в папке {BACKUP_DIR}.")
            else:
                messagebox.showwarning("Резервная копия", "Пока нет файла данных для копирования.")
        except OSError as exc:
            messagebox.showerror("Ошибка резервного копирования", str(exc))


if __name__ == "__main__":
    root = tk.Tk()
    app = ParcelApp(root)
    root.mainloop()
