/**
 * Cold email scheduler for Gmail.
 *
 * Sends ONLY drafts whose thread carries a label "sched/YYYY-MM-DD_HHMM" once that time
 * (in this project's time zone) has passed. Everything else is left alone.
 *
 * Script properties (Project Settings > Script properties):
 *   PAUSED       "true" stops all sending (kill switch). Default: not paused.
 *   DAILY_CAP    max sends per day. Default 40.
 *   ALLOWED_TO   optional comma-separated addresses. If set, a draft is sent only if every
 *                recipient is in this list (use your own address during Phase 2 testing).
 *   LOG_SHEET_ID filled in automatically the first time the script runs.
 *
 * Trigger: time-driven, function checkScheduled, every 5 minutes.
 */

var PREFIX = 'sched/';
var SENT_LABEL = 'outreach/sent';
var MISSED_LABEL = 'outreach/missed';
var STALE_MINUTES = 120;

function checkScheduled() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return; // another run is still going
  try {
    run_();
  } finally {
    lock.releaseLock();
  }
}

function run_() {
  var props = PropertiesService.getScriptProperties();
  if (String(props.getProperty('PAUSED')).toLowerCase() === 'true') return;

  var tz = Session.getScriptTimeZone();
  var now = new Date();
  var labels = GmailApp.getUserLabels().filter(function (l) {
    return l.getName().indexOf(PREFIX) === 0;
  });
  if (!labels.length) return;

  // Map thread id -> draft (drafts don't expose labels directly; their threads do).
  var draftsByThread = {};
  GmailApp.getDrafts().forEach(function (d) {
    draftsByThread[d.getMessage().getThread().getId()] = d;
  });

  var cap = parseInt(props.getProperty('DAILY_CAP') || '40', 10);
  var allowed = (props.getProperty('ALLOWED_TO') || '')
    .split(',').map(function (s) { return s.trim().toLowerCase(); }).filter(String);
  var todayKey = 'SENT_' + Utilities.formatDate(now, tz, 'yyyy-MM-dd');
  var sentToday = parseInt(props.getProperty(todayKey) || '0', 10);

  labels.forEach(function (label) {
    var when;
    try {
      when = Utilities.parseDate(label.getName().substring(PREFIX.length), tz, 'yyyy-MM-dd_HHmm');
    } catch (e) {
      log_('error', label.getName(), '', '', 'bad label format');
      return;
    }
    if (when > now) return; // not due yet

    label.getThreads(0, 100).forEach(function (thread) {
      var draft = draftsByThread[thread.getId()];
      if (!draft) { // already sent or deleted; just tidy up
        thread.removeLabel(label);
        return;
      }
      var msg = draft.getMessage();
      var to = [msg.getTo(), msg.getCc(), msg.getBcc()].join(',');
      var subject = msg.getSubject();
      var lateMin = Math.round((now - when) / 60000);

      if (!msg.getTo()) {
        log_('skipped', label.getName(), to, subject, 'empty To');
        return;
      }
      if (lateMin > STALE_MINUTES) {
        thread.removeLabel(label);
        thread.addLabel(getOrCreate_(MISSED_LABEL));
        log_('missed', label.getName(), to, subject, lateMin + ' min late, not sent; reschedule it');
        return;
      }
      if (allowed.length && !recipientsAllowed_(to, allowed)) {
        log_('blocked', label.getName(), to, subject, 'recipient not in ALLOWED_TO');
        return;
      }
      if (sentToday >= cap) {
        log_('capped', label.getName(), to, subject, 'daily cap ' + cap + ' reached');
        return;
      }
      try {
        var sent = draft.send();
        sentToday++;
        props.setProperty(todayKey, String(sentToday));
        var t = sent.getThread();
        t.removeLabel(label);
        t.addLabel(getOrCreate_(SENT_LABEL));
        log_('sent', label.getName(), to, subject, lateMin + ' min after target');
      } catch (e) {
        log_('error', label.getName(), to, subject, String(e));
      }
    });

    if (label.getThreads(0, 1).length === 0) label.deleteLabel();
  });
}

function recipientsAllowed_(to, allowed) {
  var addrs = to.match(/[^\s<>,;"]+@[^\s<>,;"]+/g) || [];
  return addrs.length > 0 && addrs.every(function (a) {
    return allowed.indexOf(a.toLowerCase()) !== -1;
  });
}

function getOrCreate_(name) {
  return GmailApp.getUserLabelByName(name) || GmailApp.createLabel(name);
}

function log_(status, label, to, subject, note) {
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty('LOG_SHEET_ID');
  var ss;
  if (id) {
    ss = SpreadsheetApp.openById(id);
  } else {
    ss = SpreadsheetApp.create('Cold email scheduler log');
    ss.getActiveSheet().appendRow(['time', 'status', 'label', 'to', 'subject', 'note']);
    props.setProperty('LOG_SHEET_ID', ss.getId());
  }
  ss.getSheets()[0].appendRow([new Date(), status, label, to, subject, note]);
}

/** Run once by hand after pasting: authorizes the script and creates the log sheet. */
function setup() {
  log_('setup', '', '', '', 'time zone ' + Session.getScriptTimeZone());
  var url = SpreadsheetApp.openById(
    PropertiesService.getScriptProperties().getProperty('LOG_SHEET_ID')).getUrl();
  Logger.log('Log sheet: ' + url);
}
