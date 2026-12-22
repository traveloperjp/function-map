/** 金額を「1,200円」の形にする。 */
export const formatPrice = (price: number) => `${addCommas(price)}円`;

function addCommas(value: number): string {
  return value.toLocaleString("ja-JP");
}
