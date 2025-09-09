import sys
import random
import time
import json
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QGridLayout,
                             QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QMessageBox, QAction, QToolBar,
                             QDialog, QTableWidget, QTableWidgetItem, QHeaderView)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QIcon

class HighScoresDialog(QDialog):
    def __init__(self, records, parent=None):
        super().__init__(parent)
        self.setWindowTitle("最佳紀錄")
        self.setMinimumWidth(400)
        self.records = records
        
        layout = QVBoxLayout(self)
        
        # 創建表格
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["玩家", "時間(秒)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        
        # 難度選擇按鈕
        difficulty_layout = QHBoxLayout()
        for difficulty in ["簡單", "中等", "困難"]:
            btn = QPushButton(difficulty)
            btn.clicked.connect(lambda checked, d=difficulty: self.show_difficulty(d))
            difficulty_layout.addWidget(btn)
        
        layout.addLayout(difficulty_layout)
        layout.addWidget(self.table)
        
        # 默認顯示"中等"難度的紀錄
        self.show_difficulty("中等")
        
        # 關閉按鈕
        close_btn = QPushButton("關閉")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)
    
    def show_difficulty(self, difficulty):
        self.table.setRowCount(0)
        
        if difficulty in self.records:
            difficulty_records = self.records[difficulty]
            
            for i, (player, time) in enumerate(difficulty_records):
                self.table.insertRow(i)
                self.table.setItem(i, 0, QTableWidgetItem(player))
                self.table.setItem(i, 1, QTableWidgetItem(str(time)))

class MinesweeperGame(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # 遊戲參數
        self.difficulty_levels = {
            "簡單": {"rows": 8, "cols": 8, "mines": 10},
            "中等": {"rows": 16, "cols": 16, "mines": 40},
            "困難": {"rows": 16, "cols": 30, "mines": 99}
        }
        
        self.current_difficulty = "中等"
        self.rows = self.difficulty_levels[self.current_difficulty]["rows"]
        self.cols = self.difficulty_levels[self.current_difficulty]["cols"]
        self.num_mines = self.difficulty_levels[self.current_difficulty]["mines"]
        
        # 遊戲狀態
        self.game_over = False
        self.first_click = True
        self.start_time = None
        self.elapsed_time = 0
        self.flags_placed = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_timer)
        
        # 滑鼠追蹤與拖動
        self.dragging = False
        self.start_button = None
        self.current_button = None
        self.grid_widget = None
        
        # 啟用滑鼠追蹤
        self.setMouseTracking(True)
        
        # 最佳紀錄
        self.records_file = "minesweeper_records.json"
        self.records = self.load_records()
        
        # 設置UI
        self.init_ui()
        
        # 初始化遊戲
        self.initialize_game()
    
    def init_ui(self):
        # 視窗設置
        self.setWindowTitle("踩地雷遊戲")
        self.setWindowIcon(QIcon.fromTheme("applications-games"))
        
        # 創建工具欄
        self.create_toolbar()
        
        # 主窗口部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        central_widget.setMouseTracking(True)
        central_widget.installEventFilter(self)
        
        # 主布局
        main_layout = QVBoxLayout(central_widget)
        
        # 控制面板
        control_layout = QHBoxLayout()
        main_layout.addLayout(control_layout)
        
        # 難度選擇
        difficulty_layout = QHBoxLayout()
        control_layout.addLayout(difficulty_layout)
        
        difficulty_layout.addWidget(QLabel("難度:"))
        self.difficulty_selector = QComboBox()
        self.difficulty_selector.addItems(list(self.difficulty_levels.keys()))
        self.difficulty_selector.setCurrentText(self.current_difficulty)
        self.difficulty_selector.currentTextChanged.connect(self.change_difficulty)
        difficulty_layout.addWidget(self.difficulty_selector)
        
        # 重新開始按鈕
        self.restart_button = QPushButton("😊")
        self.restart_button.setFixedSize(40, 40)
        self.restart_button.setFont(QFont("Segoe UI Emoji", 14))
        self.restart_button.clicked.connect(self.restart_game)
        control_layout.addWidget(self.restart_button)
        
        # 計時器與地雷計數器
        info_layout = QHBoxLayout()
        control_layout.addLayout(info_layout)
        
        # 地雷計數器
        info_layout.addWidget(QLabel("地雷:"))
        self.mines_label = QLabel(str(self.num_mines))
        self.mines_label.setFont(QFont("Arial", 10, QFont.Bold))
        self.mines_label.setFixedWidth(50)
        info_layout.addWidget(self.mines_label)
        
        # 計時器
        info_layout.addWidget(QLabel("时间:"))
        self.timer_label = QLabel("0")
        self.timer_label.setFont(QFont("Arial", 10, QFont.Bold))
        self.timer_label.setFixedWidth(50)
        info_layout.addWidget(self.timer_label)
        
        # 創建遊戲網格
        self.grid_widget = QWidget()
        self.grid_widget.setMouseTracking(True)
        self.grid_widget.installEventFilter(self)
        self.grid_layout = QGridLayout(self.grid_widget)
        self.grid_layout.setSpacing(1)
        main_layout.addWidget(self.grid_widget)
        
        # 調整視窗大小
        self.adjust_window_size()
        
        # 顯示視窗
        self.show()
    
    def create_toolbar(self):
        toolbar = QToolBar("主工具列")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        
        # 添加工具列按鈕
        actions = [
            ("新遊戲", "開始新遊戲", self.restart_game),
            ("最佳紀錄", "查看最佳紀錄", self.show_high_scores),
            ("退出", "退出遊戲", self.close)
        ]
        
        for name, tip, func in actions:
            action = QAction(name, self)
            action.setStatusTip(tip)
            action.triggered.connect(func)
            toolbar.addAction(action)
        
        # 添加狀態列
        self.statusBar()
    
    def eventFilter(self, obj, event):
        # 處理遊戲格子的事件
        if isinstance(obj, QPushButton) and hasattr(obj, 'row'):
            row, col = obj.row, obj.col
            
            if event.type() == event.MouseButtonPress:
                # 同時按下左右鍵的情況
                buttons = event.buttons()
                if buttons & Qt.LeftButton and buttons & Qt.RightButton:
                    self.handle_dual_click(row, col)
                    return True
                
                # 單獨按下左鍵
                if event.button() == Qt.LeftButton:
                    self.dragging = True
                    self.start_button = obj
                    self.current_button = obj
                    obj.setDown(True)
                    return True
                
                # 單獨按下右鍵
                elif event.button() == Qt.RightButton:
                    self.handle_right_click(row, col)
                    return True
            
            elif event.type() == event.MouseButtonRelease:
                if event.button() == Qt.LeftButton and self.dragging:
                    self.dragging = False
                    
                    if self.grid_widget:
                        release_pos = self.grid_widget.mapFromGlobal(event.globalPos())
                        release_item = self.grid_widget.childAt(release_pos)
                        
                        if self.current_button:
                            self.current_button.setDown(False)
                        
                        if isinstance(release_item, QPushButton) and hasattr(release_item, 'row'):
                            self.handle_left_click(release_item.row, release_item.col)
                    
                    self.start_button = None
                    self.current_button = None
                    return True
            
            elif event.type() == event.Enter and self.dragging:
                if self.current_button and self.current_button != obj:
                    self.current_button.setDown(False)
                self.current_button = obj
                obj.setDown(True)
                return True
        
        # 處理網格視窗的事件
        elif obj == self.grid_widget:
            if event.type() == event.MouseMove and self.dragging:
                mouse_pos = event.pos()
                item_at_pos = self.grid_widget.childAt(mouse_pos)
                
                if isinstance(item_at_pos, QPushButton) and hasattr(item_at_pos, 'row'):
                    if self.current_button and self.current_button != item_at_pos:
                        self.current_button.setDown(False)
                    self.current_button = item_at_pos
                    item_at_pos.setDown(True)
                elif self.current_button:
                    self.current_button.setDown(False)
                    self.current_button = None
                return True
            
            elif event.type() == event.Leave and self.dragging:
                if self.current_button:
                    self.current_button.setDown(False)
                    self.current_button = None
                return True
            
            elif event.type() == event.MouseButtonRelease and event.button() == Qt.LeftButton and self.dragging:
                self.dragging = False
                
                mouse_pos = event.pos()
                item_at_pos = self.grid_widget.childAt(mouse_pos)
                
                if self.current_button:
                    self.current_button.setDown(False)
                
                if isinstance(item_at_pos, QPushButton) and hasattr(item_at_pos, 'row'):
                    self.handle_left_click(item_at_pos.row, item_at_pos.col)
                
                self.start_button = None
                self.current_button = None
                return True
        
        # 視窗級別的滑鼠釋放
        if event.type() == event.MouseButtonRelease and event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            if self.current_button:
                self.current_button.setDown(False)
            self.start_button = None
            self.current_button = None
            return True
        
        # 視窗級別的滑鼠移動事件
        if event.type() == event.MouseMove and self.dragging and self.grid_widget:
            grid_rect = self.grid_widget.geometry()
            mouse_pos = self.mapFromGlobal(event.globalPos())
            
            if not grid_rect.contains(mouse_pos) and self.current_button:
                self.current_button.setDown(False)
                self.current_button = None
        
        return super().eventFilter(obj, event)
    
    def create_grid(self):
        self.clear_grid()
        
        self.buttons = []
        for r in range(self.rows):
            row_buttons = []
            for c in range(self.cols):
                button = QPushButton()
                button.setFixedSize(30, 30)
                button.setFont(QFont("Arial", 9, QFont.Bold))
                
                button.row = r
                button.col = c
                
                button.setFocusPolicy(Qt.NoFocus)
                button.installEventFilter(self)
                
                self.grid_layout.addWidget(button, r, c)
                row_buttons.append(button)
            self.buttons.append(row_buttons)
    
    def clear_grid(self):
        if hasattr(self, 'grid_layout'):
            while self.grid_layout.count():
                item = self.grid_layout.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.deleteLater()
    
    def adjust_window_size(self):
        button_size = 30
        width = self.cols * button_size + 20
        height = self.rows * button_size + 100
        self.setMinimumSize(width, height)
        self.resize(width, height)
    
    def initialize_game(self):
        # 創建遊戲板
        self.board = [[{
            "is_mine": False,
            "neighbors": 0,
            "is_revealed": False,
            "is_flagged": False
        } for _ in range(self.cols)] for _ in range(self.rows)]
        
        # 創建遊戲網格
        self.create_grid()
        
        # 重置遊戲狀態
        self.game_over = False
        self.first_click = True
        self.flags_placed = 0
        self.start_time = None
        self.elapsed_time = 0
        self.timer_label.setText("0")
        self.mines_label.setText(str(self.num_mines))
        self.restart_button.setText("😊")
        self.timer.stop()
        
        # 重置拖動狀態
        self.dragging = False
        self.start_button = None
        self.current_button = None
    
    def place_mines(self, first_row, first_col):
        # 確保第一次點擊及周圍8個格子都不是地雷
        safe_cells = [(r, c) for r in range(max(0, first_row-1), min(self.rows, first_row+2))
                     for c in range(max(0, first_col-1), min(self.cols, first_col+2))]
        
        # 隨機放置地雷
        mines_placed = 0
        while mines_placed < self.num_mines:
            r, c = random.randint(0, self.rows-1), random.randint(0, self.cols-1)
            
            if (r, c) not in safe_cells and not self.board[r][c]["is_mine"]:
                self.board[r][c]["is_mine"] = True
                mines_placed += 1
        
        # 計算每個格子周圍的地雷數
        for r in range(self.rows):
            for c in range(self.cols):
                if not self.board[r][c]["is_mine"]:
                    self.board[r][c]["neighbors"] = sum(
                        1 for dr in [-1, 0, 1] for dc in [-1, 0, 1]
                        if (dr != 0 or dc != 0) and 
                        0 <= r+dr < self.rows and 
                        0 <= c+dc < self.cols and 
                        self.board[r+dr][c+dc]["is_mine"]
                    )
    
    def handle_left_click(self, row, col):
        if self.game_over or self.board[row][col]["is_flagged"]:
            return
        
        # 第一次點擊時，配置地雷並開始計時
        if self.first_click:
            self.first_click = False
            self.place_mines(row, col)
            self.start_time = time.time()
            self.timer.start(1000)
        
        # 點擊到地雷
        if self.board[row][col]["is_mine"]:
            self.reveal_all_mines()
            QMessageBox.information(self, "遊戲結束", "踩到地雷了！遊戲結束！")
            self.game_over = True
            self.restart_button.setText("😵")
            self.timer.stop()
            return
        
        # 揭示當前格子
        self.reveal_cell(row, col)
        
        # 檢查是否勝利
        if self.check_win():
            self.handle_win()
    
    def handle_right_click(self, row, col):
        if self.game_over or self.board[row][col]["is_revealed"]:
            return
        
        # 第一次點擊時，配置地雷並開始計時
        if self.first_click:
            self.first_click = False
            self.place_mines(row, col)
            self.start_time = time.time()
            self.timer.start(1000)
        
        # 切換旗幟狀態
        cell = self.board[row][col]
        cell["is_flagged"] = not cell["is_flagged"]
        
        # 更新界面
        button = self.buttons[row][col]
        if cell["is_flagged"]:
            button.setText("🚩")
            button.setStyleSheet("color: red;")
            self.flags_placed += 1
        else:
            button.setText("")
            button.setStyleSheet("")
            self.flags_placed -= 1
        
        # 更新地雷計數器
        self.mines_label.setText(str(self.num_mines - self.flags_placed))
        
        # 檢查是否勝利
        if self.check_win():
            self.handle_win()

    def handle_dual_click(self, row, col):
        """處理左右鍵同時按下的功能 - 快速展開"""
        # 如果遊戲結束或第一次點擊，不處理
        if self.game_over or self.first_click:
            return
        
        # 只有已揭示的數字格子才能使用雙擊功能
        cell = self.board[row][col]
        if not cell["is_revealed"] or cell["neighbors"] == 0:
            return
        
        # 計算周圍標記的旗子數
        flagged_neighbors = 0
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if dr == 0 and dc == 0:
                    continue
                nr, nc = row + dr, col + dc
                if 0 <= nr < self.rows and 0 <= nc < self.cols and self.board[nr][nc]["is_flagged"]:
                    flagged_neighbors += 1
        
        # 如果旗子數正確（等於周圍的地雷數），則展開未標記且未揭示的格子
        if flagged_neighbors == cell["neighbors"]:
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = row + dr, col + dc
                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        # 只處理未標記且未揭示的格子
                        if not self.board[nr][nc]["is_flagged"] and not self.board[nr][nc]["is_revealed"]:
                            # 如果點到地雷，遊戲結束
                            if self.board[nr][nc]["is_mine"]:
                                self.reveal_all_mines()
                                QMessageBox.information(self, "遊戲結束", "踩到地雷了！遊戲結束！")
                                self.game_over = True
                                self.restart_button.setText("😵")
                                self.timer.stop()
                                return
                            # 揭示這個格子
                            self.reveal_cell(nr, nc)
            
            # 檢查是否勝利
            if self.check_win():
                self.handle_win()
    
    def handle_win(self):
        self.reveal_all_mines(flag=True)
        self.game_over = True
        self.restart_button.setText("😎")
        self.timer.stop()
        
        # 保存紀錄
        self.save_record()
        
        QMessageBox.information(self, "恭喜", f"你赢了！用时: {self.elapsed_time}秒")
    
    def reveal_cell(self, row, col):
        # 如果已經揭示，或已標記為旗幟，直接返回
        if self.board[row][col]["is_revealed"] or self.board[row][col]["is_flagged"]:
            return
        
        # 揭示當前格子
        self.board[row][col]["is_revealed"] = True
        
        # 更新按鈕顯示
        cell = self.board[row][col]
        button = self.buttons[row][col]
        
        button.setEnabled(False)
        button.setFlat(True)
        button.setStyleSheet("background-color: #ddd;")
        
        if cell["neighbors"] > 0:
            # 設置數字顏色
            colors = ["blue", "green", "red", "purple", "maroon", "turquoise", "black", "gray"]
            color = colors[cell["neighbors"]-1]
            button.setText(str(cell["neighbors"]))
            button.setStyleSheet(f"color: {color}; background-color: #ddd;")
        else:
            # 如果周圍沒有地雷，自動揭示周圍的格子
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = row + dr, col + dc
                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        self.reveal_cell(nr, nc)
    
    def reveal_all_mines(self, flag=False):
        for r in range(self.rows):
            for c in range(self.cols):
                button = self.buttons[r][c]
                if self.board[r][c]["is_mine"]:
                    if flag:
                        # 贏利時標記所有地雷
                        button.setText("🚩")
                        button.setStyleSheet("color: red;")
                    else:
                        # 失敗時顯示所有地雷
                        button.setText("💣")
                        button.setStyleSheet("background-color: red;")
                # 顯示錯誤標記
                elif self.board[r][c]["is_flagged"] and not flag:
                    button.setText("❌")
                    button.setStyleSheet("background-color: #ffcccc;")
    
    def check_win(self):
        return not any(
            not cell["is_mine"] and not cell["is_revealed"]
            for row in self.board for cell in row
        )
    
    def update_timer(self):
        if self.start_time and not self.game_over:
            self.elapsed_time = int(time.time() - self.start_time)
            self.timer_label.setText(str(self.elapsed_time))
    
    def change_difficulty(self, difficulty):
        if difficulty != self.current_difficulty:
            self.current_difficulty = difficulty
            self.rows = self.difficulty_levels[self.current_difficulty]["rows"]
            self.cols = self.difficulty_levels[self.current_difficulty]["cols"]
            self.num_mines = self.difficulty_levels[self.current_difficulty]["mines"]
            
            self.adjust_window_size()
            self.initialize_game()
    
    def restart_game(self):
        self.initialize_game()
    
    def load_records(self):
        if os.path.exists(self.records_file):
            try:
                with open(self.records_file, 'r') as f:
                    return json.load(f)
            except:
                return self.create_empty_records()
        else:
            return self.create_empty_records()
    
    def create_empty_records(self):
        return {difficulty: [] for difficulty in self.difficulty_levels}
    
    def save_records(self):
        with open(self.records_file, 'w') as f:
            json.dump(self.records, f)
    
    def save_record(self):
        reply = QMessageBox.question(self, "新紀錄", 
                                    f"你的時間是 {self.elapsed_time} 秒！要保存紀錄嗎？",
                                    QMessageBox.Yes | QMessageBox.No)
        
        if reply == QMessageBox.No:
            return
        
        player_name = "玩家"
        
        if self.current_difficulty not in self.records:
            self.records[self.current_difficulty] = []
        
        self.records[self.current_difficulty].append((player_name, self.elapsed_time))
        self.records[self.current_difficulty].sort(key=lambda x: x[1])
        self.records[self.current_difficulty] = self.records[self.current_difficulty][:5]
        
        self.save_records()
    
    def show_high_scores(self):
        dialog = HighScoresDialog(self.records, self)
        dialog.exec_()
    
    def closeEvent(self, event):
        self.save_records()
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MinesweeperGame()
    sys.exit(app.exec_())