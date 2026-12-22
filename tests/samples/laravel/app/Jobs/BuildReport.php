<?php

namespace App\Jobs;

use App\Services\OrderService;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Bus\Dispatchable;

class BuildReport implements ShouldQueue
{
    use Dispatchable;

    public function __construct(private \DateTimeInterface $date)
    {
    }

    public function handle(OrderService $orders): void
    {
        foreach ($orders->findRecentOrders() as $order) {
            logger($order->id);
        }
    }
}
