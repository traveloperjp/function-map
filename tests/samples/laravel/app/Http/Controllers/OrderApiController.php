<?php

namespace App\Http\Controllers;

use App\Models\Order;
use App\Repositories\OrderRepository;

class OrderApiController extends Controller
{
    protected OrderRepository $repository;

    public function __construct(OrderRepository $repository)
    {
        $this->repository = $repository;
    }

    public function index()
    {
        return $this->repository->findRecent(20)->map(fn (Order $order) => [
            'id' => $order->id,
            'total' => $order->calculateTotal(),
        ]);
    }

    public function destroy(Order $order)
    {
        $this->repository->delete($order);

        return response()->noContent();
    }

    public function show(Order $order)
    {
        return $order;
    }
}
