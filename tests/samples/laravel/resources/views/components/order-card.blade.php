@props(['order'])
<article><a href="{{ route('orders.show', $order) }}">{{ $order->id }}</a></article>
