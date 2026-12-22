<?php

namespace App\Repositories;

use App\Models\Order;

interface OrderRepository
{
    public function findRecent(int $count);

    public function save(Order $order): void;

    public function delete(Order $order): void;
}
