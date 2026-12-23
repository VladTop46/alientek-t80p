import sys, os, hashlib
from datetime import datetime
from pathlib import Path
import hid
from PySide6.QtCore import QTimer, QThread, Signal
from PySide6.QtWidgets import QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,QPlainTextEdit,QGroupBox,QComboBox,QMessageBox,QProgressBar
from firmware import inspect_file
from updater import HidSession, device_info, load_firmware, flash

class Worker(QThread):
    result=Signal(object)
    failure=Signal(str)
    progress=Signal(int,int)
    def __init__(self,path,stock=None):
        super().__init__(); self.path=path; self.stock=stock
    def run(self):
        try:
            with HidSession(self.path) as session:
                result=device_info(session.exchange) if self.stock is None else flash(session.exchange,self.stock,self.progress.emit)
            self.result.emit(result)
        except Exception as e: self.failure.emit(str(e))


class Window(QWidget):
    def __init__(self):
        super().__init__(); self.resize(820,680); self.ru=False; self.path=None; self.previous=None; self.last_error=None; self.events=[]; self.devices=[]; self.worker=None; self.probed=None; self.probed_path=None; self.image_info=None
        layout=QVBoxLayout(self); top=QHBoxLayout(); self.heading=QLabel('<h2>Alientek Firmware Updater</h2>'); top.addWidget(self.heading,1)
        lang=QComboBox(); lang.addItems(['English','Русский']); top.addWidget(lang); layout.addLayout(top)
        self.dg=QGroupBox(); dl=QVBoxLayout(self.dg); self.status=QLabel(); dl.addWidget(self.status); self.dev=QPlainTextEdit(); self.dev.setReadOnly(True); self.dev.setMaximumHeight(105); dl.addWidget(self.dev); layout.addWidget(self.dg)
        self.fg=QGroupBox(); fl=QVBoxLayout(self.fg); row=QHBoxLayout(); self.open=QPushButton(); self.open.clicked.connect(self.browse); row.addWidget(self.open); self.filename=QLabel(); row.addWidget(self.filename,1); fl.addLayout(row); self.info=QPlainTextEdit(); self.info.setReadOnly(True); self.info.setMinimumHeight(245); fl.addWidget(self.info); layout.addWidget(self.fg,2)
        self.lg=QGroupBox(); ll=QVBoxLayout(self.lg); self.log=QPlainTextEdit(); self.log.setReadOnly(True); self.log.document().setMaximumBlockCount(300); ll.addWidget(self.log); layout.addWidget(self.lg,1)
        self.probe_button=QPushButton(); self.probe_button.clicked.connect(self.probe_device); layout.addWidget(self.probe_button); self.progress_bar=QProgressBar(); layout.addWidget(self.progress_bar); self.update_button=QPushButton(); self.update_button.setEnabled(False); self.update_button.clicked.connect(self.start_flash); layout.addWidget(self.update_button); self.note=QLabel(); self.note.setWordWrap(True); layout.addWidget(self.note)
        lang.currentIndexChanged.connect(self.language); lang.setCurrentIndex(1); self.timer=QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(1500); self.refresh()
    def translate_text(self,en,ru): return ru if self.ru else en
    def language(self,i):
        self.ru=bool(i); t=self.translate_text; self.setWindowTitle(t('Alientek Updater — Updater 0.5','Alientek Updater — Прошивальщик 0.5')); self.dg.setTitle(t('USB device','USB-устройство')); self.fg.setTitle(t('Firmware file','Файл прошивки')); self.lg.setTitle(t('Event log','Журнал событий')); self.open.setText(t('Open ATK file','Открыть ATK')); self.probe_button.setText(t('Read device information','Прочитать информацию устройства')); self.update_button.setText(t('Update firmware','Обновить прошивку')); self.note.setText(t('Experimental updater. Confirm V4.0 manually. Remove the tip and use a direct USB connection.','Экспериментальный прошивальщик. Подтвердите V4.0 вручную. Снимите жало и подключите напрямую к USB.')); self.render_devices(); self.render_file(); self.render_log()
    def log_event(self,en,ru):
        self.events.append((datetime.now().strftime('%H:%M:%S'),en,ru)); self.events=self.events[-300:]; self.render_log()
    def render_log(self):
        self.log.setPlainText('\n'.join(f'[{stamp}] {self.translate_text(en,ru)}' for stamp,en,ru in self.events)); sb=self.log.verticalScrollBar(); sb.setValue(sb.maximum())
    def refresh(self):
        try:
            ds=hid.enumerate(0x413d,0x2107); current={os.fsdecode(d['path']) for d in ds}; old=self.previous or set()
            for p in sorted(current-old): self.log_event(f'Connected: {p}',f'Подключено: {p}')
            for p in sorted(old-current): self.log_event(f'Disconnected: {p}',f'Отключено: {p}')
            if self.previous is None and not current: self.log_event('Waiting for USB device','Ожидание USB-устройства')
            self.previous=current; self.devices=ds; self.last_error=None
        except Exception as e:
            if str(e)!=self.last_error: self.log_event(f'USB error: {e}',f'Ошибка USB: {e}')
            self.last_error=str(e); self.devices=[]
        if self.probed_path not in [d['path'] for d in self.devices]: self.probed=None; self.probed_path=None
        self.render_devices(); self.refresh_buttons()
    def render_devices(self):
        t=self.translate_text; self.status.setText(self.last_error or t(f'Devices found: {len(self.devices)}',f'Найдено устройств: {len(self.devices)}'))
        s='\n\n'.join(f"{d.get('manufacturer_string')} {d.get('product_string')} | 413D:2107\n{t('Path','Путь')}: {os.fsdecode(d['path'])}\n{t('Serial','Серийный номер')}: {d.get('serial_number')}" for d in self.devices)
        if self.dev.toPlainText()!=s: self.dev.setPlainText(s)
    def browse(self):
        p,_=QFileDialog.getOpenFileName(self,self.translate_text('Select firmware','Выберите прошивку'),'','ATK (*.atk);;All files (*)')
        if p:
            self.path=p; self.render_file(); self.refresh_buttons(); self.log_event(f'File selected: {Path(p).name}',f'Выбран файл: {Path(p).name}')
    def render_file(self):
        t=self.translate_text
        self.image_info=None
        self.filename.setText(Path(self.path).name if self.path else t('No file selected','Файл не выбран'))
        if not self.path:
            self.info.clear()
            return
        try:
            a=inspect_file(self.path)
            self.image_info=a
            labels=[('model','Model','Модель'),('version','Version (filename)','Версия (из имени)'),('total','File size, bytes','Размер файла, байт'),('payload','Payload, bytes','Данные, байт'),('declared','Declared size, bytes','Заявленный размер, байт'),('date','Build date','Дата сборки'),('sha','SHA-256','SHA-256')]
            lines=[f'{t(en,ru)}: {a[k]}' for k,en,ru in labels]
            lines+=['',
                t('Header and size: OK','Заголовок и размер: OK') if a['valid'] else t('ERROR: payload size mismatch','ОШИБКА: размер данных не совпадает'),
                t('Header CRC16','CRC16 в заголовке')+': '+a['header_crc'],
                t('Decoded CRC16/MODBUS','CRC16/MODBUS декодированных данных')+': '+a['decoded_crc']+(' — OK' if a['crc_ok'] else ' — FAIL'),
                t('Stock reference (SHA-256 match)','Штатный эталон (SHA-256 совпадает)') if a['reference_match'] else t('Non-reference image (modified or unknown)','Неэталонная прошивка (изменённая или неизвестная)'),
                t('Image checks passed; compatibility is not guaranteed','Проверки файла пройдены; совместимость не гарантируется') if a['flash_allowed'] else t('Update blocked: ','Обновление заблокировано: ')+a['flash_error']]
            self.info.setPlainText('\n'.join(lines))
        except Exception as e:
            self.info.setPlainText(f'{t("Error","Ошибка")}: {e}')
    def refresh_buttons(self):
        idle=self.worker is None
        self.probe_button.setEnabled(idle and len(self.devices)==1)
        self.open.setEnabled(idle)
        allowed=bool(idle and len(self.devices)==1 and self.probed and self.probed_path==self.devices[0]['path'] and self.probed['model']=='ATK-PTT80P' and self.probed['area']==187 and self.image_info and self.image_info['flash_allowed'])
        self.update_button.setEnabled(allowed)
    def probe_device(self):
        if len(self.devices)!=1 or self.worker is not None: return
        self.probed=None; self.probed_path=self.devices[0]['path']; self.launch(self.probed_path)
    def start_flash(self):
        if not self.update_button.isEnabled() or self.worker is not None:
            return
        t=self.translate_text
        try:
            stock=load_firmware(self.path)
            digest=hashlib.sha256(stock[0]+stock[1]).hexdigest()
            if digest!=self.image_info['sha']:
                raise ValueError(t('File changed after inspection; select it again.','Файл изменился после проверки; выберите его заново.'))
        except Exception as e:
            self.log_event(str(e),str(e))
            self.render_file()
            self.refresh_buttons()
            return
        if not self.image_info['reference_match']:
            msg=t('WARNING: non-reference firmware. CRC proves consistency, not safe operation. Only proceed if you know this image is for your T80P V4.0.','ВНИМАНИЕ: неэталонная прошивка. CRC подтверждает целостность, но не безопасность работы. Продолжайте только если уверены, что образ предназначен для вашего T80P V4.0.')
        else:
            msg=t('Stock reference image verified by SHA-256.','SHA-256 штатной прошивки совпадает с эталоном.')
        msg+='\n\n'+Path(self.path).name+'\nSHA-256: '+digest+'\n\n'+t('Confirm T80P V4.0, tip removed, direct USB connection. Do not disconnect during update. Proceed?','Подтвердите T80P V4.0, снятое жало и прямое USB-подключение. Не отключайте кабель. Продолжить?')
        target=self.probed_path
        probed=self.probed
        answer=QMessageBox.question(self,t('Confirm firmware update','Подтверждение обновления'),msg,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes:
            return
        if not self.update_button.isEnabled() or self.probed_path!=target or self.probed is not probed or self.worker is not None:
            self.log_event('Device changed; probe again.','Устройство изменилось; повторите опрос.')
            return
        # The validated bytes shown in the confirmation are retained in memory.
        self.progress_bar.setValue(0)
        self.launch(target,stock)
    def launch(self,path,stock=None):
        self.timer.stop(); self.worker=Worker(path,stock); self.worker.result.connect(self.worker_result); self.worker.failure.connect(self.worker_failure); self.worker.progress.connect(lambda n,total:self.progress_bar.setValue(n*100//total)); self.worker.finished.connect(self.worker_finished); self.refresh_buttons(); self.worker.start()
    def worker_result(self,info):
        msg=' | '.join(f'{k}={v}' for k,v in info.items()); self.log_event(msg,msg)
        if self.worker.stock is None: self.probed=info
        else:
            self.probed=None; self.progress_bar.setValue(100); self.log_event('Final ACK received. Verify version on device after restart.','Получен финальный ACK. Проверьте версию на устройстве после перезапуска.')
    def worker_failure(self,message):
        self.probed=None; self.log_event(f'Operation stopped: {message}',f'Операция остановлена: {message}')
        if self.worker.stock is not None: self.log_event('Update incomplete; do not assume success. Use manufacturer recovery instructions.','Обновление не завершено. Используйте инструкцию восстановления производителя.')
    def worker_finished(self):
        self.worker.deleteLater(); self.worker=None; self.timer.start(1500); self.refresh()
    def closeEvent(self,event):
        if self.worker is not None: event.ignore()
        else: super().closeEvent(event)
if __name__=='__main__':
    app=QApplication(sys.argv); w=Window(); w.show(); sys.exit(app.exec())
