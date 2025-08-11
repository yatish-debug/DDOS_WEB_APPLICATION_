import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  vus: 20,
  duration: '3m',
};

export default function () {
  const base = 'http://openresty:8080';
  http.get(`${base}/`);
  http.get(`${base}/api/`);
  sleep(1);
}