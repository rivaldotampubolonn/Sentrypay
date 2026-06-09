// Simple end-to-end smoke test (login -> submit -> wait for socket event)
// Configure via env or edit defaults below.
const axios = require('axios');
const { io } = require('socket.io-client');

const GATEWAY = process.env.GATEWAY_URL || 'http://localhost:4000';
const LOGIN_PATH = '/auth/login';
const SUBMIT_PATH = '/transactions/submit';

const DEMO_EMAIL = process.env.DEMO_EMAIL || 'demo@example.com';
const DEMO_PASSWORD = process.env.DEMO_PASSWORD || 'demo-password';

async function login() {
  const resp = await axios.post(GATEWAY + LOGIN_PATH, { email: DEMO_EMAIL, password: DEMO_PASSWORD });
  return resp.data.token || resp.data.accessToken || resp.data.token;
}

async function submitTransaction(token) {
  const payload = {
    transaction_id: require('crypto').randomUUID(),
    amount: 199000,
    merchant: 'Test Shop',
    mcc: 5411,
    latitude: -6.2,
    longitude: 106.8,
    device_id: 'test-device',
    card_id: 'test-card',
    timestamp: new Date().toISOString()
  };

  const resp = await axios.post(GATEWAY + SUBMIT_PATH, payload, {
    headers: { Authorization: `Bearer ${token}` }
  });
  return resp.data;
}

async function run() {
  try {
    console.log('Logging in...');
    const token = await login();
    console.log('Token acquired');

    console.log('Connecting socket...');
    const socket = io(GATEWAY, { auth: { token }, transports: ['websocket','polling'] });

    socket.on('connect', () => console.log('Socket connected:', socket.id));
    socket.on('connect_error', (err) => console.error('Socket connect_error', err));

    socket.on('fraud_alert', (data) => {
      console.log('Received fraud_alert:', data);
      socket.disconnect();
      process.exit(0);
    });

    socket.on('transaction_accepted', (d) => console.log('transaction_accepted', d));

    console.log('Submitting transaction...');
    const submit = await submitTransaction(token);
    console.log('Submit response:', submit);

    console.log('Waiting up to 30s for socket events...');
    setTimeout(() => {
      console.warn('No fraud_alert within timeout; exiting');
      socket.disconnect();
      process.exit(2);
    }, 30000);
  } catch (err) {
    console.error('E2E failed', err?.response?.data || err.message || err);
    process.exit(1);
  }
}

run();
