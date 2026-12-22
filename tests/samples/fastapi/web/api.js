import axios from 'axios';

export const loadOrders = () => axios.get('/api/orders');
export const removeOrder = (id) => axios.delete(`/api/orders/${id}`);
export const saveOrder = (id) => axios.post(`/legacy/orders/${id}`);
