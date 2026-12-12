const crypto = require('crypto');
const nodemailer = require('nodemailer');

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function timingSafeMatch(provided, expected) {
  if (typeof provided !== 'string' || typeof expected !== 'string') {
    return false;
  }
  const a = Buffer.from(provided, 'utf8');
  const b = Buffer.from(expected, 'utf8');
  if (a.length !== b.length) {
    return false;
  }
  return crypto.timingSafeEqual(a, b);
}

module.exports = async function handler(req, res) {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Cache-Control', 'no-store');

  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return res.status(405).json({ error: 'Method not allowed' });
  }

  const relaySecret = (process.env.EMAIL_RELAY_SECRET || '').trim();
  const gmailUser = (process.env.GMAIL_USER || '').trim();
  const gmailPass = (process.env.GMAIL_APP_PASSWORD || '').trim();

  if (!relaySecret || !gmailUser || !gmailPass) {
    console.error('Email relay misconfigured: missing required environment variables.');
    return res.status(500).json({ error: 'Email relay is not configured' });
  }

  const providedSecret = req.headers['x-relay-secret'];
  if (!timingSafeMatch(providedSecret, relaySecret)) {
    return res.status(401).json({ error: 'Unauthorized' });
  }

  let body = req.body;
  if (typeof body === 'string') {
    try {
      body = JSON.parse(body);
    } catch {
      return res.status(400).json({ error: 'Invalid JSON payload' });
    }
  }
  if (!body || typeof body !== 'object') {
    return res.status(400).json({ error: 'Request body must be a JSON object' });
  }

  const to = typeof body.to === 'string' ? body.to.trim() : '';
  const subject = typeof body.subject === 'string' ? body.subject.trim() : '';
  const text = typeof body.text === 'string' ? body.text.trim() : '';
  const html = typeof body.html === 'string' ? body.html.trim() : '';

  if (!to || to.length > 254 || /[\r\n]/.test(to) || !EMAIL_REGEX.test(to)) {
    return res.status(400).json({ error: 'Invalid recipient email address' });
  }
  if (!subject || subject.length > 200 || /[\r\n]/.test(subject)) {
    return res.status(400).json({ error: 'Subject is required and must be at most 200 characters' });
  }
  if (!text || text.length > 20000) {
    return res.status(400).json({ error: 'Text body is required and must be at most 20000 characters' });
  }
  if (html && html.length > 50000) {
    return res.status(400).json({ error: 'HTML body must be at most 50000 characters' });
  }

  try {
    const transporter = nodemailer.createTransport({
      service: 'gmail',
      auth: {
        user: gmailUser,
        pass: gmailPass,
      },
    });

    await transporter.sendMail({
      from: `HerAscend <${gmailUser}>`,
      to,
      subject,
      text,
      ...(html ? { html } : {}),
    });

    return res.status(200).json({ ok: true });
  } catch (err) {
    console.error('Email relay send failure:', err && err.code ? err.code : 'UNKNOWN_ERROR');
    return res.status(502).json({ error: 'Failed to send email' });
  }
};
