// k6 WebSocket load test for baseline measurement.
// Each virtual user connects to /ws/{user_id}, sends one user_message,
// and records latency until ai_response is received.

import ws from 'k6/ws';
import { check, sleep } from 'k6';
import { SharedArray } from 'k6/data';
import { Trend, Counter, Rate } from 'k6/metrics';

const tokens = new SharedArray('tokens', function () {
  return JSON.parse(open('./tokens.json'));
});

const QUERIES = [
  'What is your refund policy?',
  'How much is shipping?',
  'If I order today, when will it ship?',
  'How long does refund processing take?',
  'Can I refund an opened product?',
  'Check the status of order A101.',
  'Can I cancel order B202?',
  'How much refund can I get for order C303?',
  'Connect me to a human agent.',
];

const BASE_WS = __ENV.BASE_WS || 'ws://localhost:8001';
const RESPONSE_TIMEOUT_MS = parseInt(__ENV.RESPONSE_TIMEOUT_MS || '30000');

const messageLatency = new Trend('ai_message_latency_ms', true);
const messageSuccess = new Rate('ai_message_success');
const messageErrors = new Counter('ai_message_errors');
const wsHandshakeOk = new Rate('ws_handshake_ok');

export const options = {
  scenarios: {
    baseline: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '30s', target: 50 },
        { duration: '3m', target: 50 },
        { duration: '30s', target: 0 },
      ],
      gracefulRampDown: '30s',
    },
  },
  thresholds: {
    ai_message_success: ['rate>0.90'],
    ai_message_latency_ms: ['p(95)<15000'],
    ws_handshake_ok: ['rate>0.99'],
  },
};

function pickQuery() {
  return QUERIES[Math.floor(Math.random() * QUERIES.length)];
}

export default function () {
  const slot = tokens[(__VU - 1) % tokens.length];
  const url = `${BASE_WS}/ws/${slot.user_id}?token=${encodeURIComponent(slot.token)}`;
  const query = pickQuery();

  const res = ws.connect(url, {}, function (socket) {
    let sentAt = 0;
    let responded = false;

    socket.on('open', () => {
      sentAt = Date.now();
      socket.send(JSON.stringify({ type: 'user_message', message: query }));
    });

    socket.on('message', (raw) => {
      let data;
      try {
        data = JSON.parse(raw);
      } catch (e) {
        return;
      }
      if (data.type === 'ai_response') {
        messageLatency.add(Date.now() - sentAt);
        messageSuccess.add(true);
        responded = true;
        socket.close();
      } else if (data.type === 'error') {
        messageErrors.add(1);
        messageSuccess.add(false);
        responded = true;
        socket.close();
      }
    });

    socket.on('error', () => {
      if (!responded) {
        messageErrors.add(1);
        messageSuccess.add(false);
      }
    });

    socket.setTimeout(() => {
      if (!responded) {
        messageErrors.add(1);
        messageSuccess.add(false);
        socket.close();
      }
    }, RESPONSE_TIMEOUT_MS);
  });

  const handshakeOk = res && res.status === 101;
  wsHandshakeOk.add(handshakeOk ? 1 : 0);
  check(res, { 'WS handshake 101': () => handshakeOk });
  sleep(1);
}
