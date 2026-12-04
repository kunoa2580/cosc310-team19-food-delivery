const deliveryLabels = {
    pending: "Pending dispatch",
    out_for_delivery: "Out for delivery",
    completed: "Delivered",
};

const readyOrderActions = {
    placed: ["Confirm order", "confirmed"],
    confirmed: ["Start preparing", "preparing"],
    preparing: ["Mark ready", "ready"],
};

function deliveryPath(orderId) {
    return `/orders/${orderId}/delivery`;
}

async function showDeliveryProgress(orderId) {
    const output = element("delivery-tracking-result");
    output.textContent = "";
    const delivery = await api(deliveryPath(orderId));
    if (delivery) {
        output.textContent = `Order #${orderId} · ${deliveryLabels[delivery.status]}`;
        return;
    }
    const order = await api(`/orders/${orderId}`);
    const label = order.status === "cancelled" ? "Cancelled" : "Waiting for a delivery to be created";
    output.textContent = `Order #${orderId} · ${label}`;
}

async function changeManagedDelivery(orderId, method, values = null) {
    await api(deliveryPath(orderId), method, values);
    await showManagedDelivery(orderId);
}

function driverAssignmentForm(orderId, driverName) {
    const form = textNode("form", "", "account-form");
    const label = textNode("label", "Driver name");
    const input = document.createElement("input");
    input.name = "driver_name";
    input.required = true;
    input.maxLength = 100;
    input.value = driverName || "";
    label.append(input);
    form.append(label, textNode("button", "Save driver"));
    form.addEventListener("submit", function (event) {
        event.preventDefault();
        run(function () {
            return changeManagedDelivery(orderId, "PATCH", { driver_name: input.value });
        });
    });
    return form;
}

function showDeliveryActions(output, order, delivery) {
    const orderId = order.order_id;
    const readyAction = readyOrderActions[order.status];
    if (readyAction) {
        const [label, nextStatus] = readyAction;
        output.append(actionButton(label, async function () {
            await api(`/orders/${orderId}/status`, "PATCH", { status: nextStatus });
            await showManagedDelivery(orderId);
        }));
    } else if (!delivery && order.status === "ready") {
        output.append(actionButton("Create delivery", function () {
            return changeManagedDelivery(orderId, "POST");
        }));
    } else if (delivery?.status === "pending" && order.status === "ready") {
        output.append(driverAssignmentForm(orderId, delivery.driver_name));
        if (delivery.driver_name) {
            output.append(actionButton("Dispatch", function () {
                return changeManagedDelivery(orderId, "PATCH", { status: "out_for_delivery" });
            }));
        }
    } else if (delivery?.status === "out_for_delivery" && order.status === "out_for_delivery") {
        output.append(actionButton("Complete delivery", function () {
            return changeManagedDelivery(orderId, "PATCH", { status: "completed" });
        }));
    }
}

async function showManagedDelivery(orderId) {
    const output = element("delivery-management-result");
    output.replaceChildren();
    const order = await api(`/orders/${orderId}`);
    const delivery = await api(deliveryPath(orderId));
    output.append(
        textNode("h3", `Order #${orderId} · ${order.status.replaceAll("_", " ")}`),
        textNode("p", delivery ? deliveryLabels[delivery.status] : "No delivery created")
    );
    if (delivery?.driver_name) output.append(textNode("p", `Driver · ${delivery.driver_name}`));
    if (delivery?.delivery_address) output.append(textNode("p", `Address · ${delivery.delivery_address}`));
    showDeliveryActions(output, order, delivery);
}

function bindDeliveryLookup(formId, load) {
    const form = element(formId);
    form.addEventListener("submit", function (event) {
        event.preventDefault();
        run(function () { return load(form.elements.order_id.valueAsNumber); });
    });
}

bindDeliveryLookup("delivery-tracking-form", showDeliveryProgress);
bindDeliveryLookup("delivery-management-form", showManagedDelivery);

// Clear order details when a view closes so a different account cannot see the previous lookup.
const deliveryViewObserver = new MutationObserver(function (changes) {
    for (const { target } of changes) {
        if (target.id === "manage-view") {
            element("delivery-management").hidden = target.hidden || !canManageRestaurants();
            if (target.hidden) {
                element("delivery-management-form").reset();
                element("delivery-management-result").replaceChildren();
            }
        } else if (target.hidden) {
            element("delivery-tracking-form").reset();
            element("delivery-tracking-result").textContent = "";
        }
    }
});

for (const viewId of ["manage-view", "order-history-view"]) {
    deliveryViewObserver.observe(element(viewId), { attributes: true, attributeFilter: ["hidden"] });
}
