import { configureStore } from "@reduxjs/toolkit";
import { manufacturerApi } from "../services/manufacturerApi";
import uiReducer from "./uiSlice";

export const store = configureStore({
  reducer: {
    ui: uiReducer,
    [manufacturerApi.reducerPath]: manufacturerApi.reducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware()
      .concat(manufacturerApi.middleware),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
