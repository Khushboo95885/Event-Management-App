import Flashbar from "@cloudscape-design/components/flashbar";
import { useDispatch, useSelector } from "react-redux";
import { dismissFlash } from "../store/flash/flashSlice";

export default function FlashMessages() {
  const items = useSelector((state) => state.flash.items);
  const dispatch = useDispatch();

  return (
    <div className="flash-host">
      <Flashbar
        items={items.map((item) => ({
          type: item.type,
          content: item.content,
          dismissible: true,
          dismissLabel: "Dismiss",
          id: item.id,
          onDismiss: () => dispatch(dismissFlash(item.id)),
        }))}
      />
    </div>
  );
}
