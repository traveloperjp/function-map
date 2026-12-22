import { Hono } from 'hono';

const app = new Hono();

app.get('/hello/:name', (context) => context.text(greet(context.req.param('name'))));
app.post('/hello', createGreeting);

function greet(name: string) {
  return `こんにちは、${name}`;
}

function createGreeting(context: any) {
  return context.json({ text: greet('新しい人') });
}

export default app;
