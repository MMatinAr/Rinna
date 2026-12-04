import { useState } from "react";
import { MapPin } from "lucide-react";
import RinnaSelect from "./RinnaSelect";

const CITIES = ["تهران","کرج","مشهد","اصفهان","شیراز","تبریز","قم","رشت","اهواز","کرمان","یزد","ارومیه","زنجان","قزوین","ساری","گرگان","بندرعباس","بوشهر","خرم‌آباد","سنندج","کرمانشاه","همدان","اراک","بجنورد","بیرجند","زاهدان","ایلام","شهرکرد","یاسوج","اردبیل","تمام شهرها"];
const KEY = "rinna-selected-city";
const options = CITIES.map(city => ({ value: city, label: city }));

export default function LocationExperience() {
  const [city, setCity] = useState(() => localStorage.getItem(KEY) || "");

  const chooseCity = (next: string) => {
    setCity(next);
    localStorage.setItem(KEY, next);
    window.dispatchEvent(new CustomEvent("rinna-city-updated", { detail: next }));
  };

  return (
    <div className="rinna-city-control" dir="rtl">
      <MapPin size={15} aria-hidden="true" />
      <span>شهر</span>
      <RinnaSelect
        value={city}
        options={options}
        onChange={chooseCity}
        placeholder="انتخاب شهر"
        ariaLabel="انتخاب شهر برای نمایش تأمین‌کنندگان"
        className="rinna-city-select"
      />
    </div>
  );
}
