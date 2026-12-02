/**
 * Общий счётчик номеров счетов KRD-000000 для приложения TECEspring и журнал этих счетов.
 *
 * Где живёт: Google Таблица → Расширения → Apps Script. Вставьте этот код вместо пустой функции,
 * затем «Начать развертывание» → «Новое развертывание» → тип «Веб-приложение»,
 * «Запуск от имени» — от вашего имени, «У кого есть доступ» — «Все». Скопируйте адрес веб-приложения
 * (https://script.google.com/macros/s/…/exec) — его прописывают в www/app.js, константа KRD_URL.
 *
 * Каждый вызов выдаёт следующий номер и добавляет строку на лист «Счета KRD»: номер, когда создан, дата счёта,
 * продавец, покупатель, ИНН, сумма, позиций. Номера идут подряд для всех телефонов: два счёта одновременно
 * не получат один номер (LockService). Если в приложении номер ввели вручную, он записывается как есть,
 * а счётчик продолжает с большего из двух.
 * Начать нумерацию не с 1: Файл → Настройки проекта → Свойства скрипта → last = последний выданный номер.
 */
function doGet(e) {
  var p = e.parameter || {};
  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    var book = SpreadsheetApp.getActive();
    var sheet = book.getSheetByName('Счета KRD') || book.insertSheet('Счета KRD');
    if (sheet.getLastRow() === 0) {
      sheet.appendRow(['Номер', 'Создан', 'Дата счёта', 'Продавец', 'Покупатель', 'ИНН покупателя', 'Сумма, ₽', 'Позиций']);
      sheet.setFrozenRows(1);
    }
    var props = PropertiesService.getScriptProperties();
    var last = Number(props.getProperty('last') || 0);
    var typed = Number((String(p.no || '').match(/(\d+)\s*$/) || [])[1] || 0);
    var n = typed || last + 1;
    props.setProperty('last', String(Math.max(last, n)));
    var no = 'KRD-' + ('000000' + n).slice(-6);
    sheet.appendRow([no, new Date(), p.date || '', p.seller || '', p.buyer || '', p.inn || '', Number(p.sum) || '', Number(p.lines) || '']);
    return ContentService.createTextOutput(JSON.stringify({ no: no })).setMimeType(ContentService.MimeType.JSON);
  } finally {
    lock.releaseLock();
  }
}
