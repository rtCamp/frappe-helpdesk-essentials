<!-- New file (no stock equivalent): inline (non-popover) version of the stock
     Filter, used by the view editor. -->
<template>
  <div class="rounded-lg border border-outline-gray-2 bg-surface-base">
    <div class="p-2">
      <template v-if="filters.size">
        <div v-for="(f, i) in filters" :key="i" class="mb-3">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-start gap-2 flex-1">
              <div
                class="!min-w-[140px] flex justify-center items-center gap-1"
              >
                <div class="w-13 pl-2 text-end text-base text-ink-gray-5">
                  {{ i == 0 ? "Where" : "And" }}
                </div>
                <Autocomplete
                  v-model="f.field.fieldname"
                  :options="filterableFields.data"
                  :placeholder="__('Field')"
                  @update:model-value="(e) => updateFilter(e, i)"
                />
              </div>
              <div>
                <FormControl
                  :model-value="f.operator"
                  type="select"
                  :options="getOperators(f.field.fieldtype, f.field.fieldname)"
                  :placeholder="__('Equals')"
                  @update:model-value="(v) => updateOperator(v, f)"
                />
              </div>
              <div class="!min-w-[140px] flex-1">
                <component
                  :is="getValueControl(f)"
                  :model-value="f.value"
                  :placeholder="
                    f.operator == 'is' || f.operator == 'is not'
                      ? __('Select Option')
                      : __('Value')
                  "
                  @change="(v) => updateValue(v, f)"
                  @update:model-value="(v) => updateValue(v, f)"
                />
              </div>
              <Button variant="ghost" icon="x" @click="removeFilter(i)" />
            </div>
          </div>
        </div>
      </template>
      <div
        v-else
        class="mb-2 flex h-7 items-center px-1 text-sm text-ink-gray-5"
      >
        {{ __("No filters — choose a field to filter by") }}
      </div>
      <div
        class="flex items-center justify-between gap-2 border-t border-outline-gray-2 pt-2 mt-1"
      >
        <Autocomplete
          :options="filterableFields.data"
          :placeholder="__('Field')"
          @update:model-value="(e) => setfilter(e)"
        >
          <template #target="{ togglePopover }">
            <Button
              class="!text-ink-gray-5"
              variant="ghost"
              :label="__('Add Filter')"
              @click="togglePopover()"
            >
              <template #prefix>
                <FeatherIcon name="plus" class="h-4" />
              </template>
            </Button>
          </template>
        </Autocomplete>
        <Button
          v-if="filters.size"
          class="!text-ink-gray-5"
          variant="ghost"
          :label="__('Clear All')"
          @click="clearfilter"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { Link, StarRating } from "@/components";
import {
  Autocomplete,
  Button,
  DatePicker,
  DateRangePicker,
  DateTimePicker,
  FeatherIcon,
  FormControl,
} from "frappe-ui";
import { computed, h, inject } from "vue";
import MultiTagFilter from "../MultiTagFilter.vue";
import { __ } from "@/translation";

function debounce(fn, delay) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}

const typeCheck = ["Check"];
const typeLink = ["Link", "Dynamic Link"];
const typeNumber = ["Float", "Int", "Currency", "Percent"];
const typeSelect = ["Select"];
const typeString = ["Data", "Long Text", "Small Text", "Text Editor", "Text"];
const typeDate = ["Date", "Datetime"];
const typeRating = ["Rating"];

const listViewData = inject("listViewData");
const listViewActions = inject("listViewActions");
const { list, filterableFields } = listViewData;

const filters = computed(() => {
  if (!list) return new Set();
  const allFilters = list?.params?.filters || list.data?.params?.filters;
  if (!allFilters || !filterableFields.data) return new Set();
  return convertFilters(filterableFields.data, allFilters);
});

function convertFilters(data, allFilters) {
  const converted = [];
  for (let [key, value] of Object.entries(allFilters)) {
    const field = data.find((candidate) => candidate.fieldname === key);
    if (typeof value !== "object" || !value) {
      value = ["=", value];
      if (field?.fieldtype === "Check") {
        value = ["equals", value[1] ? "Yes" : "No"];
      }
    }
    if (typeof value[1] === "number") {
      value[1] = value[1].toString();
    }
    if (field) {
      converted.push({
        field,
        fieldname: key,
        operator: oppositeOperatorMap[value[0]],
        value: value[1],
      });
    }
  }
  return new Set(converted);
}

function getOperators(fieldtype, fieldname) {
  let options = [];
  if (typeString.includes(fieldtype)) {
    options.push(
      { label: "Equals", value: "equals" },
      { label: "Not Equals", value: "not equals" },
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
      { label: "In", value: "in" },
      { label: "Not In", value: "not in" },
      { label: "Is", value: "is" }
    );
  }
  if (fieldname === "_assign" || fieldname === "_user_tags") {
    return [
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
      { label: "Is", value: "is" },
    ];
  }
  if (typeNumber.includes(fieldtype)) {
    options.push(
      { label: "Equals", value: "equals" },
      { label: "Not Equals", value: "not equals" },
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
      { label: "In", value: "in" },
      { label: "Not In", value: "not in" },
      { label: "Is", value: "is" },
      { label: "<", value: "<" },
      { label: ">", value: ">" },
      { label: "<=", value: "<=" },
      { label: ">=", value: ">=" }
    );
  }
  if (typeSelect.includes(fieldtype)) {
    options.push(
      { label: "Equals", value: "equals" },
      { label: "Not Equals", value: "not equals" },
      { label: "In", value: "in" },
      { label: "Not In", value: "not in" },
      { label: "Is", value: "is" }
    );
  }
  if (typeLink.includes(fieldtype)) {
    options.push(
      { label: "Equals", value: "equals" },
      { label: "Not Equals", value: "not equals" },
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
      { label: "In", value: "in" },
      { label: "Not In", value: "not in" },
      { label: "Is", value: "is" }
    );
  }
  if (typeCheck.includes(fieldtype)) {
    options.push({ label: "Equals", value: "equals" });
  }
  if (["Duration"].includes(fieldtype)) {
    options.push(
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
      { label: "In", value: "in" },
      { label: "Not In", value: "not in" },
      { label: "Is", value: "is" }
    );
  }
  if (typeDate.includes(fieldtype)) {
    options.push(
      { label: "Equals", value: "equals" },
      { label: "Not Equals", value: "not equals" },
      { label: "Is", value: "is" },
      { label: ">", value: ">" },
      { label: "<", value: "<" },
      { label: ">=", value: ">=" },
      { label: "<=", value: "<=" },
      { label: "Between", value: "between" },
      { label: "Timespan", value: "timespan" }
    );
  }
  if (typeRating.includes(fieldtype)) {
    options.push(
      { label: "Equals", value: "equals" },
      { label: "Not Equals", value: "not equals" },
      { label: "Is", value: "is" },
      { label: ">", value: ">" },
      { label: "<", value: "<" },
      { label: ">=", value: ">=" },
      { label: "<=", value: "<=" }
    );
  }
  return options;
}

function getValueControl(f) {
  const { field, operator } = f;
  const { fieldtype, options } = field;

  if (field.fieldname === "_user_tags") {
    if (operator === "is") {
      return h(FormControl, {
        type: "select",
        options: [
          { label: "Set", value: "set" },
          { label: "Not Set", value: "not set" },
        ],
      });
    }
    return h(MultiTagFilter, {
      doctype: "Tag",
      searchField: "name",
      labelField: "name",
      valueField: "name",
      pageLength: 10,
      modelValue: f.value || "",
      onChange: (v) => updateValue(v, f),
    });
  } else if (operator === "is") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: "Set", value: "set" },
        { label: "Not Set", value: "not set" },
      ],
    });
  } else if (operator === "timespan") {
    return h(FormControl, { type: "select", options: timespanOptions });
  } else if (["like", "not like", "in", "not in"].includes(operator)) {
    return h(FormControl, { type: "text" });
  } else if (typeSelect.includes(fieldtype) || typeCheck.includes(fieldtype)) {
    const choices =
      fieldtype === "Check" ? ["Yes", "No"] : getSelectOptions(options);
    return h(FormControl, {
      type: "select",
      options: choices.map((choice) => ({ label: choice, value: choice })),
    });
  } else if (typeLink.includes(fieldtype)) {
    if (fieldtype === "Dynamic Link") {
      return h(FormControl, { type: "text" });
    }
    return h(Link, { class: "form-control", doctype: options, value: f.value });
  } else if (typeNumber.includes(fieldtype)) {
    return h(FormControl, { type: "number" });
  } else if (typeDate.includes(fieldtype) && operator === "between") {
    return h(DateRangePicker, { value: f.value, iconLeft: "" });
  } else if (typeDate.includes(fieldtype)) {
    return h(fieldtype === "Date" ? DatePicker : DateTimePicker, {
      value: f.value,
      iconLeft: "",
    });
  } else if (typeRating.includes(fieldtype)) {
    return h(StarRating, {
      rating: f.value || 0,
      static: false,
      class: "truncate",
      "onUpdate:modelValue": (v) => updateValue(v, f),
    });
  } else {
    return h(FormControl, { type: "text" });
  }
}

function getDefaultValue(field) {
  if (typeSelect.includes(field.fieldtype))
    return getSelectOptions(field.options)[0];
  if (typeCheck.includes(field.fieldtype)) return "Yes";
  if (typeDate.includes(field.fieldtype)) return null;
  if (typeRating.includes(field.fieldtype)) return 0;
  return "";
}

function getDefaultOperator(fieldtype, fieldname = null) {
  if (fieldname === "_assign" || fieldname === "_user_tags") return "like";
  if (typeSelect.includes(fieldtype)) return "equals";
  if (typeCheck.includes(fieldtype) || typeNumber.includes(fieldtype))
    return "equals";
  if (typeDate.includes(fieldtype)) return "between";
  if (typeLink.includes(fieldtype)) return "equals";
  if (typeRating.includes(fieldtype)) return "equals";
  return "like";
}

function getSelectOptions(options) {
  return options.split("\n");
}

function setfilter(data) {
  if (!data) return;
  filters.value.add({
    field: {
      label: data.label,
      fieldname: data.value,
      fieldtype: data.fieldtype,
      options: data.options,
    },
    fieldname: data.value,
    operator: getDefaultOperator(data.fieldtype, data.fieldname),
    value: getDefaultValue(data),
  });
  apply();
}

function updateFilter(data, index) {
  filters.value.delete(Array.from(filters.value)[index]);
  filters.value.add({
    fieldname: data.value,
    operator: getDefaultOperator(data.fieldtype),
    value: getDefaultValue(data),
    field: {
      label: data.label,
      fieldname: data.value,
      fieldtype: data.fieldtype,
      options: data.options,
    },
  });
  apply();
}

function removeFilter(index) {
  filters.value.delete(Array.from(filters.value)[index]);
  apply();
}

function clearfilter() {
  filters.value.clear();
  apply();
}

function updateValue(value, filter) {
  value = value?.target ? value.target.value : value;
  if (filter.operator === "between") {
    filter.value = [value.split(",")[0], value.split(",")[1]];
  } else {
    filter.value = value;
  }
  debouncedApply();
}

function updateOperator(newOperatorValue, filter) {
  const oldOperatorValue = filter.operator;
  filter.operator = newOperatorValue;
  if (!isSameTypeOperator(oldOperatorValue, newOperatorValue)) {
    filter.value = getDefaultValue(filter.field);
  }
  if (newOperatorValue === "is" || newOperatorValue === "is not") {
    filter.value = "set";
  }
  apply();
}

function isSameTypeOperator(oldOperator, newOperator) {
  const textOperators = [
    "equals",
    "not equals",
    "in",
    "not in",
    ">",
    "<",
    ">=",
    "<=",
  ];
  return (
    textOperators.includes(oldOperator) && textOperators.includes(newOperator)
  );
}

const debouncedApply = debounce(apply, 400);

function apply() {
  const filterList = Array.from(filters.value, (filter) => ({
    fieldname: filter.fieldname,
    operator: filter.operator,
    value: filter.value,
    toBoolean: filter.field.fieldtype === "Check",
  }));
  listViewActions.applyFilters(parseFilters(filterList));
}

function parseFilters(filterList) {
  return filterList.map(transformIn).reduce((parsed, filter) => {
    if (["equals", "="].includes(filter.operator)) {
      if (filter.toBoolean) {
        parsed[filter.fieldname] =
          filter.value === "Yes"
            ? true
            : filter.value === "No"
            ? false
            : filter.value;
      } else {
        parsed[filter.fieldname] = filter.value;
      }
    } else {
      parsed[filter.fieldname] = [
        operatorMap[filter.operator.toLowerCase()],
        filter.value,
      ];
    }
    return parsed;
  }, {});
}

// Wraps like values in %; each tag of a _user_tags filter is wrapped separately.
function transformIn(filter) {
  if (
    filter.fieldname === "_user_tags" &&
    ["like", "not like"].includes(filter.operator)
  ) {
    const tags = filter.value
      .split(",")
      .map((tag) => tag.trim())
      .filter(Boolean);
    filter.value = tags.map((tag) => `%${tag}%`).join(",");
  }
  if (filter.operator.includes("like") && !filter.value.includes("%")) {
    filter.value = `%${filter.value}%`;
  }
  return filter;
}

const operatorMap = {
  is: "is",
  "is not": "is not",
  in: "in",
  "not in": "not in",
  equals: "=",
  "not equals": "!=",
  yes: true,
  no: false,
  like: "LIKE",
  "not like": "NOT LIKE",
  ">": ">",
  "<": "<",
  ">=": ">=",
  "<=": "<=",
  between: "between",
  timespan: "timespan",
};

const oppositeOperatorMap = {
  is: "is",
  "=": "equals",
  "!=": "not equals",
  equals: "equals",
  "is not": "is not",
  true: "yes",
  false: "no",
  LIKE: "like",
  "NOT LIKE": "not like",
  in: "in",
  "not in": "not in",
  ">": ">",
  "<": "<",
  ">=": ">=",
  "<=": "<=",
  between: "between",
  timespan: "timespan",
};

const timespanOptions = [
  { label: "Last Week", value: "last week" },
  { label: "Last Month", value: "last month" },
  { label: "Last Quarter", value: "last quarter" },
  { label: "Last 6 Months", value: "last 6 months" },
  { label: "Last Year", value: "last year" },
  { label: "Yesterday", value: "yesterday" },
  { label: "Today", value: "today" },
  { label: "Tomorrow", value: "tomorrow" },
  { label: "This Week", value: "this week" },
  { label: "This Month", value: "this month" },
  { label: "This Quarter", value: "this quarter" },
  { label: "This Year", value: "this year" },
  { label: "Next Week", value: "next week" },
  { label: "Next Month", value: "next month" },
  { label: "Next Quarter", value: "next quarter" },
  { label: "Next 6 Months", value: "next 6 months" },
  { label: "Next Year", value: "next year" },
];
</script>
