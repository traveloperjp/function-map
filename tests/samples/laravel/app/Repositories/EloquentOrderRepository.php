<?php

namespace App\Repositories;

use App\Models\Order;

final class EloquentOrderRepository implements OrderRepository
{
    public function findRecent(int $count)
    {
        return Order::query()->latest()->limit($count)->get();
    }

    public function save(Order $order): void
    {
        $order->save();
    }

    public function delete(Order $order): void
    {
        $order->delete();
    }
}
