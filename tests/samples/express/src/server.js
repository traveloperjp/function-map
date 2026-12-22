import express from 'express';
import { ordersRouter } from './routes/orders.js';
import { logRequest, handleError } from './middleware.js';

const app = express();
app.use(logRequest);
app.use('/api/orders', ordersRouter);
app.use(handleError);
app.get('/health', (request, response) => response.send(describeHealth()));

function describeHealth() {
  return 'ok';
}

app.listen(3000);
