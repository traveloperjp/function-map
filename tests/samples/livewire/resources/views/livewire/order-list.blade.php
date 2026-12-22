<div>
    <input wire:model.live="search">
    @foreach ($orders as $order)
        <button wire:click="remove({{ $order->id }})">削除</button>
    @endforeach
</div>
