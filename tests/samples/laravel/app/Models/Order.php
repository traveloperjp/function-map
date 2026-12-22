<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\HasMany;

class Order extends Model
{
    public function items(): HasMany
    {
        return $this->hasMany(OrderItem::class);
    }

    public function calculateTotal(): int
    {
        return $this->items->sum(fn (OrderItem $item) => $item->calculateSubtotal());
    }

    public function addItem(array $attributes): void
    {
        $this->items()->create($attributes);
    }

    public function isOwnedBy(?int $userId): bool
    {
        return $this->user_id === $userId;
    }
}
