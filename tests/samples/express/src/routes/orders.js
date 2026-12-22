import { Router } from 'express';
import * as store from '../store.js';

export const ordersRouter = Router();

ordersRouter.get('/', listOrders);
ordersRouter.post('/', requireUser, async (request, response) => {
  const order = await store.add(request.body);
  response.status(201).json(order);
});
ordersRouter.route('/:id').get(showOrder).delete(removeOrder);

function requireUser(request, response, next) {
  next();
}

async function listOrders(request, response) {
  response.json(await store.findAll());
}

async function showOrder(request, response) {
  response.json(await store.find(request.params.id));
}

const removeOrder = async (request, response) => {
  await store.remove(request.params.id);
  response.sendStatus(204);
};
