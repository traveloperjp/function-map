<?php

namespace App\Services;

use App\Events\OrderPlaced;
use App\Models\Order;
use App\Repositories\OrderRepository;
use Illuminate\Support\Collection;

class OrderService
{
    private const RECENT_COUNT = 20;

    public function __construct(private OrderRepository $repository)
    {
    }

    public function findRecentOrders(): Collection
    {
        return $this->repository->findRecent(self::RECENT_COUNT);
    }

    public function placeOrder(array $attributes): Order
    {
        $order = Order::create($attributes);
        foreach ($attributes['items'] as $item) {
            $order->addItem($item);
        }
        $this->repository->save($order);
        event(new OrderPlaced($order));

        return $order;
    }
}
