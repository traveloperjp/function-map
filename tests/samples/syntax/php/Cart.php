<?php

declare(strict_types=1);

namespace Shop\Cart;

use InvalidArgumentException;
use function Shop\Support\{format_price, write_log as record};

#[\Attribute(\Attribute::TARGET_CLASS)]
final class Audited
{
    public function __construct(public string $name = 'cart') {}
}

enum Status: string
{
    case Open = 'open';
    case Closed = 'closed';

    public function label(): string
    {
        return match ($this) {
            self::Open => $this->decorate('受付中'),
            self::Closed => '終了',
        };
    }

    private function decorate(string $text): string { return "[{$text}]"; }

    public static function fromRequest(array $input): self
    {
        return self::tryFrom($input['status'] ?? '') ?? self::Open;
    }
}

trait CountsItems
{
    private array $items = [];

    public function count(): int { return \count($this->items); }

    abstract protected function touch(): void;
}

#[Audited(name: 'cart')]
abstract class BaseCart
{
    public function __construct(protected ?Status $status = null)
    {
        $this->status ??= Status::fromRequest([]);
    }

    protected function touch(): void
    {
        record('touch');
    }

    public static function empty(): static
    {
        return new static();
    }
}

final class Cart extends BaseCart
{
    use CountsItems;

    public const LIMIT = 10;

    public function add(string $sku, int ...$prices): static
    {
        if ($this->count() >= self::LIMIT) {
            throw new InvalidArgumentException(<<<TEXT
                上限は {$this->describeLimit()} です }
                TEXT);
        }
        $total = array_sum(array_map(fn (int $price): int => $this->withTax($price), $prices));
        $this->items[$sku] = compact('sku', 'total');
        $this->touch();

        return $this;
    }

    public function summary(): string
    {
        $lines = array_map([$this, 'line'], $this->items);
        usort($lines, $this->compare(...));
        $status = $this->status?->label();
        // "{" と } を含むコメント
        return $status . ' ' . format_price($this->count()) . implode("\n", $lines);
    }

    private function line(array $item): string { return $item['sku'] . '：' . $item['total']; }

    private function compare(string $a, string $b): int { return $a <=> $b; }

    private function withTax(int $price): int { return (int) ($price * 1.1); }

    private function describeLimit(): string { return self::LIMIT . '件'; }
}

function make_cart(): Cart
{
    $listener = new class {
        public function handle(Cart $cart): string { return $cart->summary(); }
    };
    $cart = Cart::empty()->add('book', 100, 200);
    if (!$cart instanceof Cart): return new Cart(); endif;

    return $listener->handle($cart) ? $cart : $cart->add(sku: 'pen');
}
