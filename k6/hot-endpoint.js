import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  vus: 300,
  duration: '3m',
  thresholds: {
    http_req_failed: ['rate<0.05'],
  },
};

export default function () {
  const url = 'http://openresty:8080/login';
  http.get(url, { headers: { 'User-Agent': 'k6-ddos-demo' } });
  sleep(0.1);
}