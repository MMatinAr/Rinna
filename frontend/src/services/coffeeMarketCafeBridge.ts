import type { CoffeeOrder } from "./coffeeMarketCart";

export type CafeCoffeePriceProposal={
  id:string; orderId:string; productId:string; productName:string; roastery:string;
  previousPrice:number; currentPrice:number; difference:number; differencePercent:number;
  createdAt:string; status:"pending"|"reviewed"|"dismissed";
};
type CafeInventoryRow={name:string;unit:string;qty:number;min:number};
type CafeProcurementOrder={id:string;supplier:string;date:string;items:string;total:number;status:"در انتظار تأیید"|"در حال آماده‌سازی"|"ارسال شده"|"تحویل شده"};
type CafeExpenseRow={id:string;title:string;category:string;amount:number;date:string;note:string};
const read=<T,>(key:string,fallback:T):T=>{try{const raw=localStorage.getItem(key);return raw?JSON.parse(raw) as T:fallback;}catch{return fallback;}};
const write=(key:string,value:unknown)=>localStorage.setItem(key,JSON.stringify(value));
const scoped=(slug:string,key:string)=>`rinna-cafe:${slug}:${key}`;

export function recordCoffeeMarketCafePurchase(order:CoffeeOrder,cafeSlug:string){
  const inventoryKey=scoped(cafeSlug,"inventory");
  const inventory=read<CafeInventoryRow[]>(inventoryKey,[]);
  const nextInventory=[...inventory];
  for(const item of order.items){
    const amountKg=item.weightGrams*item.quantity/1000;
    const existing=nextInventory.find(row=>row.name.trim().toLowerCase()===item.name.trim().toLowerCase()&&["کیلوگرم","گرم"].includes(row.unit));
    if(existing){existing.qty=Number((existing.qty+(existing.unit==="گرم"?amountKg*1000:amountKg)).toFixed(3));}
    else nextInventory.unshift({name:item.name,unit:"کیلوگرم",qty:Number(amountKg.toFixed(3)),min:0});
  }
  write(inventoryKey,nextInventory);
  window.dispatchEvent(new CustomEvent("rinna-inventory-updated",{detail:{key:inventoryKey,stock:nextInventory}}));

  const ordersKey=scoped(cafeSlug,"orders");
  const cafeOrders=read<CafeProcurementOrder[]>(ordersKey,[]);
  if(!cafeOrders.some(entry=>entry.id===order.id)){
    const roasteries=[...new Set(order.items.map(item=>item.roastery))];
    cafeOrders.unshift({id:order.id,supplier:"بازار قهوه RINNA · "+roasteries.join("، "),date:new Date(order.createdAt).toLocaleString("fa-IR"),items:order.items.map(item=>item.name+" · "+item.weightLabel+" × "+item.quantity.toLocaleString("fa-IR")).join("، "),total:order.total,status:"در انتظار تأیید"});
    write(ordersKey,cafeOrders);
    window.dispatchEvent(new CustomEvent("rinna-cafe-purchase-updated",{detail:{key:ordersKey}}));
  }

  const expensesKey=scoped(cafeSlug,"rinna-cafe-expenses");
  const expenses=read<CafeExpenseRow[]>(expensesKey,[]);
  if(!expenses.some(entry=>entry.id==="EXP-"+order.id)){
    expenses.unshift({id:"EXP-"+order.id,title:"خرید قهوه از بازار RINNA · "+order.id,category:"مواد اولیه",amount:order.total,date:order.createdAt,note:order.items.map(item=>item.name+" × "+item.quantity).join("، ")});
    write(expensesKey,expenses);
    window.dispatchEvent(new CustomEvent("rinna-cafe-expenses-updated",{detail:{key:expensesKey}}));
  }

  const historyKey=scoped(cafeSlug,"coffee-market-price-history");
  const history=read<Record<string,number>>(historyKey,{});
  const proposalKey=scoped(cafeSlug,"rinna-cafe-price-proposals");
  const proposals=read<CafeCoffeePriceProposal[]>(proposalKey,[]);
  let created=0;
  for(const item of order.items){
    const previous=history[item.productId];
    if(typeof previous==="number"&&previous>0&&previous!==item.price){
      const difference=item.price-previous;
      proposals.unshift({id:"CPP-"+order.id+"-"+item.productId,orderId:order.id,productId:item.productId,productName:item.name,roastery:item.roastery,previousPrice:previous,currentPrice:item.price,difference,differencePercent:Number((difference/previous*100).toFixed(1)),createdAt:order.createdAt,status:"pending"});
      created++;
    }
    history[item.productId]=item.price;
  }
  write(historyKey,history);
  if(created)write(proposalKey,proposals);
  return {inventoryItems:nextInventory.length,priceProposalsCreated:created};
}
