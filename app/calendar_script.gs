// Lets Symphony add things to your Google Calendar. It lives in your own Google account.
// It can only do three things: say hello, add an event, and remove an event that it added itself.
// It never reads your calendar or sends anything from it anywhere.

const SECRET = '{{SECRET}}'; // only your laptop knows this, so nobody else can use the link

function doPost(e) {
  let ask = {};
  try { ask = JSON.parse(e.postData.contents); } catch (err) {}
  if (ask.secret !== SECRET) return answer({ ok: false, why: 'wrong secret' });
  const calendar = CalendarApp.getDefaultCalendar();

  if (ask.do === 'hello') return answer({ ok: true, calendar: calendar.getName() });

  if (ask.do === 'add') {
    const title = String(ask.title).slice(0, 200);
    const event = ask.day
      ? calendar.createAllDayEvent(title, new Date(ask.day[0], ask.day[1] - 1, ask.day[2], 12))
      : calendar.createEvent(title, new Date(ask.start), new Date(ask.end));
    event.setTag('symphony', 'yes');
    if (ask.alert) {
      event.removeAllReminders();
      event.addPopupReminder(ask.alert); // minutes before it starts
    }
    return answer({ ok: true, id: event.getId() });
  }

  if (ask.do === 'undo') {
    const event = calendar.getEventById(ask.id);
    if (!event || event.getTag('symphony') !== 'yes') return answer({ ok: false, why: 'not mine' });
    event.deleteEvent();
    return answer({ ok: true });
  }
  return answer({ ok: false, why: 'unknown request' });
}

function answer(result) {
  return ContentService.createTextOutput(JSON.stringify(result)).setMimeType(ContentService.MimeType.JSON);
}
